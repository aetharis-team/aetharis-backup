"""Auth endpoints: register, login, refresh, logout, me, RGPD profile."""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from jwt.exceptions import PyJWTError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.cookies import (
    clear_refresh_cookie,
    set_refresh_cookie,
)
from backend.core.deps import get_cache, get_current_user, get_current_user_allow_inactive, get_db
from backend.core.middleware import RateLimitDep
from backend.core.models import User
from backend.core.schemas import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    UserResponse,
)
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

_login_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_auth_login)
_register_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_auth_register)
_refresh_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_auth_refresh)
_gdpr_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_auth_gdpr)

_LOCKOUT_PREFIX = "auth:lockout:"
_LOCKOUT_MAX_ATTEMPTS = 5
_LOCKOUT_TTL = 15 * 60  # 15 minutes


async def _check_account_lockout(cache: RedisCache, email: str) -> None:
    """Raise 401 if the account is temporarily locked due to repeated failures."""
    raw = await cache.raw_get(f"{_LOCKOUT_PREFIX}{email}")
    if raw is not None and int(raw) >= _LOCKOUT_MAX_ATTEMPTS:
        logger.warning("AUDIT: action=login_locked email=%s", email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account temporarily locked. Try again later.",
        )


async def _record_failed_login(cache: RedisCache, email: str) -> None:
    """Increment failed login counter for the account."""
    key = f"{_LOCKOUT_PREFIX}{email}"
    raw = await cache.raw_get(key)
    count = int(raw) + 1 if raw is not None else 1
    await cache.raw_setex(key, _LOCKOUT_TTL, str(count))


async def _clear_login_failures(cache: RedisCache, email: str) -> None:
    """Reset failed login counter on successful login."""
    await cache._redis.delete(f"{_LOCKOUT_PREFIX}{email}")


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_register_rate_limit)],
)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)) -> User:
    """Register a new user.

    SEC-3: Always returns 201 to prevent email enumeration.
    If the email already exists, returns a dummy response indistinguishable from success.
    """
    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        consented_at=datetime.now(UTC),
        newsletter_opt_in=body.newsletter_opt_in,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        logger.warning("AUDIT: action=register_duplicate")
        # Return a dummy response indistinguishable from a real registration
        now = datetime.now(UTC)
        return User(
            id=uuid.uuid4(),
            email=body.email,
            hashed_password="",
            role="user",
            is_active=True,
            created_at=now,
            consented_at=now,
            newsletter_opt_in=body.newsletter_opt_in,
        )
    await db.refresh(user)
    return user


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(_login_rate_limit)])
async def login(
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> LoginResponse:
    """Authenticate user. Access token in body, refresh token in httpOnly cookie."""
    await _check_account_lockout(cache, body.email)
    settings = get_settings()
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if not user:
        verify_password(
            body.password, "$2b$12$kaJtQbLjMpswH7FwbqhkO.XbSj6keuggrfac2.Kk1mubyTQFhoLMm"
        )
        logger.warning("AUDIT: action=login_failed email=%s", body.email)
        await _record_failed_login(cache, body.email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not verify_password(body.password, user.hashed_password):
        logger.warning("AUDIT: action=login_failed email=%s", body.email)
        await _record_failed_login(cache, body.email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        logger.warning("AUDIT: action=login_inactive email=%s", body.email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")
    await _clear_login_failures(cache, body.email)
    logger.info("AUDIT: action=login_success email=%s", user.email)
    refresh_token = create_refresh_token(
        user.email,
        settings.secret_key,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )
    set_refresh_cookie(response, refresh_token)
    return LoginResponse(
        access_token=create_access_token(
            user.email, settings.secret_key, role=user.role, user_id=str(user.id)
        ),
    )


_JTI_BLACKLIST_PREFIX = "jti:blacklist:"


@router.post("/refresh", response_model=LoginResponse, dependencies=[Depends(_refresh_rate_limit)])
async def refresh(
    response: Response,
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    aetharis_refresh: str | None = Cookie(None),
) -> LoginResponse:
    """Exchange refresh cookie for new access token + new refresh cookie."""
    if not aetharis_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token"
        )
    settings = get_settings()
    try:
        payload = decode_token(aetharis_refresh, settings.secret_key)
    except PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        ) from None
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    # Check JTI blacklist (token revocation)
    old_jti = payload.get("jti")
    if old_jti and await cache.raw_get(f"{_JTI_BLACKLIST_PREFIX}{old_jti}"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked"
        )

    email = payload.get("sub")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive"
        )

    # Blacklist old JTI before issuing new token
    jti_ttl = settings.refresh_token_expire_days * 24 * 3600
    if old_jti:
        await cache.raw_setex(f"{_JTI_BLACKLIST_PREFIX}{old_jti}", jti_ttl, "1")

    new_refresh = create_refresh_token(
        user.email,
        settings.secret_key,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )
    set_refresh_cookie(response, new_refresh)
    return LoginResponse(
        access_token=create_access_token(
            user.email, settings.secret_key, role=user.role, user_id=str(user.id)
        ),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    _current_user: User = Depends(get_current_user),
    cache: RedisCache = Depends(get_cache),
    aetharis_refresh: str | None = Cookie(None),
) -> None:
    """Clear the refresh cookie and blacklist its JTI."""
    if aetharis_refresh:
        settings = get_settings()
        try:
            payload = decode_token(aetharis_refresh, settings.secret_key)
            jti = payload.get("jti")
            if jti:
                jti_ttl = settings.refresh_token_expire_days * 24 * 3600
                await cache.raw_setex(f"{_JTI_BLACKLIST_PREFIX}{jti}", jti_ttl, "1")
        except PyJWTError:
            pass
    clear_refresh_cookie(response)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's profile."""
    return current_user


# -- RGPD endpoints -----------------------------------------------------------

from backend.api.v1.auth_schemas import (  # noqa: E402
    DeletionResponse,
    GDPRExportResponse,
    ProfileUpdateRequest,
)
from backend.core.gdpr_service import GDPRService  # noqa: E402

_gdpr = GDPRService()


@router.get("/export", response_model=GDPRExportResponse, dependencies=[Depends(_gdpr_rate_limit)])
async def export_data(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Export all user data (RGPD portability)."""
    return await _gdpr.export_user_data(current_user.id, db)


@router.post(
    "/delete-account", response_model=DeletionResponse, dependencies=[Depends(_gdpr_rate_limit)]
)
async def delete_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeletionResponse:
    """Request account deletion (soft delete with 48h grace period)."""
    await _gdpr.request_deletion(current_user.id, db)
    return DeletionResponse(
        message="Account scheduled for deletion. You have 48 hours to cancel.",
    )


@router.post(
    "/cancel-deletion", response_model=UserResponse, dependencies=[Depends(_gdpr_rate_limit)]
)
async def cancel_deletion(
    current_user: User = Depends(get_current_user_allow_inactive),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Cancel a pending account deletion request."""
    await _gdpr.cancel_deletion(current_user.id, db)
    await db.refresh(current_user)
    return current_user


@router.patch("/profile", response_model=UserResponse)
async def update_profile(
    body: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Update user profile (newsletter preference)."""
    if body.newsletter_opt_in is not None:
        current_user.newsletter_opt_in = body.newsletter_opt_in
    await db.commit()
    await db.refresh(current_user)
    return current_user

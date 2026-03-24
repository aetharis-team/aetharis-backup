"""Auth endpoints: register, login, refresh, logout, me, RGPD profile."""

import logging

from fastapi import APIRouter, Cookie, Depends, Header, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.auth_schemas import (
    DeletionResponse,
    GDPRExportResponse,
    ProfileUpdateRequest,
)
from backend.api.v1.auth_service import AuthService
from backend.core.config import get_settings
from backend.core.cookies import clear_refresh_cookie, set_refresh_cookie
from backend.core.deps import get_cache, get_current_user, get_current_user_allow_inactive, get_db
from backend.core.gdpr_service import GDPRService
from backend.core.middleware import RateLimitDep
from backend.core.models import User
from backend.core.schemas import LoginRequest, LoginResponse, RegisterRequest, UserResponse
from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

_login_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_auth_login)
_register_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_auth_register)
_refresh_rate_limit = RateLimitDep("10/minute")
_gdpr_rate_limit = RateLimitDep("3/minute")

_gdpr = GDPRService()


def _auth_service(
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> AuthService:
    """DI factory for AuthService."""
    return AuthService(db, cache)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_register_rate_limit)],
)
async def register(body: RegisterRequest, service: AuthService = Depends(_auth_service)) -> User:
    """Register a new user. Returns 201 (dummy on duplicate for anti-enumeration)."""
    return await service.register(body)


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(_login_rate_limit)])
async def login(
    body: LoginRequest,
    response: Response,
    service: AuthService = Depends(_auth_service),
) -> LoginResponse:
    """Authenticate user. Access token in body, refresh token in httpOnly cookie."""
    access_token, refresh_token = await service.login(body.email, body.password)
    set_refresh_cookie(response, refresh_token)
    return LoginResponse(access_token=access_token)


@router.post("/refresh", response_model=LoginResponse, dependencies=[Depends(_refresh_rate_limit)])
async def refresh(
    response: Response,
    service: AuthService = Depends(_auth_service),
    aetharis_refresh: str | None = Cookie(None),
) -> LoginResponse:
    """Exchange refresh cookie for new access token + new refresh cookie."""
    access_token, new_refresh = await service.refresh(aetharis_refresh)
    set_refresh_cookie(response, new_refresh)
    return LoginResponse(access_token=access_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    _current_user: User = Depends(get_current_user),
    service: AuthService = Depends(_auth_service),
    aetharis_refresh: str | None = Cookie(None),
    authorization: str | None = Header(None),
) -> None:
    """Clear the refresh cookie and blacklist both refresh and access JTIs."""
    raw_access_token = None
    if authorization and authorization.startswith("Bearer "):
        raw_access_token = authorization[7:]
    await service.logout(aetharis_refresh, access_token=raw_access_token)
    clear_refresh_cookie(response)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's profile."""
    return current_user


# -- RGPD endpoints -----------------------------------------------------------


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
    service: AuthService = Depends(_auth_service),
) -> User:
    """Update user profile (newsletter preference)."""
    return await service.update_profile(current_user, body)

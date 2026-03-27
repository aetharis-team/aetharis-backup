"""Auth service -- orchestrates login, register, refresh, and logout."""

import logging
from datetime import UTC, datetime, timedelta

from jwt.exceptions import PyJWTError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.auth_helpers import build_dummy_user, validate_refresh_payload
from backend.api.v1.auth_repository import AuthRepository, TokenRepository
from backend.api.v1.auth_schemas import ProfileUpdateRequest
from backend.core.config import get_settings
from backend.core.exceptions import AuthenticationError
from backend.core.models import User
from backend.core.schemas import RegisterRequest
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

# Dummy hash for constant-time comparison on non-existent users (timing attack mitigation)
_DUMMY_HASH = "$2b$12$kaJtQbLjMpswH7FwbqhkO.XbSj6keuggrfac2.Kk1mubyTQFhoLMm"


class AuthService:
    """Orchestrates authentication flows."""

    def __init__(self, db: AsyncSession, cache: RedisCache) -> None:
        self._db = db
        self._auth_repo = AuthRepository(db)
        self._token_repo = TokenRepository(cache)

    async def register(self, body: RegisterRequest) -> User:
        """Register a new user. Returns dummy user if email already exists."""
        user = User(
            email=body.email,
            hashed_password=hash_password(body.password),
            consented_at=datetime.now(UTC),
            newsletter_opt_in=body.newsletter_opt_in,
        )
        result = await self._auth_repo.create_user(user)
        if result is None:
            return build_dummy_user(body.email, body.newsletter_opt_in)
        return result

    async def login(self, email: str, password: str) -> tuple[str, str]:
        """Authenticate user. Returns (access_token, refresh_token).

        Raises AuthenticationError on failure (invalid credentials, lockout, inactive).
        """
        # GDPR note: These AUDIT logs intentionally include email addresses for
        # security traceability (login attempts, account lockouts). Ensure log
        # retention policy complies with data protection regulations.
        if await self._token_repo.is_locked_out(email):
            logger.warning("AUDIT: action=login_locked email=%s", email)
            raise AuthenticationError("Account temporarily locked. Try again later.")

        user = await self._auth_repo.find_by_email(email)
        if not user:
            verify_password(password, _DUMMY_HASH)  # constant-time
            logger.warning("AUDIT: action=login_failed email=%s", email)
            await self._token_repo.record_failed_login(email)
            raise AuthenticationError("Invalid credentials")

        if not verify_password(password, user.hashed_password):
            logger.warning("AUDIT: action=login_failed email=%s", email)
            await self._token_repo.record_failed_login(email)
            raise AuthenticationError("Invalid credentials")

        if not user.is_active:
            await self._token_repo.clear_login_failures(email)
            logger.warning("AUDIT: action=login_inactive email=%s", email)
            raise AuthenticationError("Inactive user")

        await self._token_repo.clear_login_failures(email)
        logger.info("AUDIT: action=login_success email=%s", user.email)

        settings = get_settings()
        refresh_token = create_refresh_token(
            user.email,
            settings.secret_key,
            expires_delta=timedelta(days=settings.refresh_token_expire_days),
        )
        access_token = create_access_token(
            user.email, settings.secret_key, role=user.role, user_id=str(user.id)
        )
        return access_token, refresh_token

    async def refresh(self, refresh_token: str | None) -> tuple[str, str]:
        """Exchange refresh token for new access + refresh tokens.

        Raises AuthenticationError on invalid/revoked/missing token or inactive user.
        """
        if not refresh_token:
            raise AuthenticationError("Missing refresh token")

        settings = get_settings()
        try:
            payload = decode_token(refresh_token, settings.secret_key)
        except PyJWTError:
            raise AuthenticationError("Invalid refresh token") from None

        email = validate_refresh_payload(payload)

        old_jti = payload.get("jti")
        if old_jti and await self._token_repo.is_jti_blacklisted(str(old_jti)):
            raise AuthenticationError("Token has been revoked")

        user = await self._auth_repo.find_by_email(email)
        if not user or not user.is_active:
            raise AuthenticationError("User not found or inactive")

        # Blacklist old JTI before issuing new tokens
        jti_ttl = settings.refresh_token_expire_days * 24 * 3600
        if old_jti:
            await self._token_repo.blacklist_jti(str(old_jti), jti_ttl)

        new_refresh = create_refresh_token(
            user.email,
            settings.secret_key,
            expires_delta=timedelta(days=settings.refresh_token_expire_days),
        )
        access_token = create_access_token(
            user.email, settings.secret_key, role=user.role, user_id=str(user.id)
        )
        return access_token, new_refresh

    async def logout(self, refresh_token: str | None, *, access_token: str | None = None) -> None:
        """Blacklist refresh and access token JTIs. Best-effort: logs failures."""
        settings = get_settings()

        # Blacklist refresh token JTI
        if refresh_token:
            try:
                payload = decode_token(refresh_token, settings.secret_key)
                jti = payload.get("jti")
                if jti:
                    jti_ttl = settings.refresh_token_expire_days * 24 * 3600
                    await self._token_repo.blacklist_jti(str(jti), jti_ttl)
            except PyJWTError:
                logger.warning("AUDIT: action=logout_refresh_jti_blacklist_failed", exc_info=True)

        # Blacklist access token JTI (GH-420)
        if access_token:
            try:
                payload = decode_token(access_token, settings.secret_key)
                jti = payload.get("jti")
                if jti:
                    access_ttl = 900  # 15 min (access token max lifetime)
                    await self._token_repo.blacklist_jti(str(jti), access_ttl)
            except PyJWTError:
                logger.warning("AUDIT: action=logout_access_jti_blacklist_failed", exc_info=True)

    async def update_profile(self, user: User, body: ProfileUpdateRequest) -> User:
        """Update user profile fields."""
        if body.newsletter_opt_in is not None:
            user.newsletter_opt_in = body.newsletter_opt_in
        return await self._auth_repo.update_user(user)

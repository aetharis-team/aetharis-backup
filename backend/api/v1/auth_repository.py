"""Auth repository -- all SQL and Redis I/O for authentication."""

import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import User
from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

_LOCKOUT_PREFIX = "auth:lockout:"
_LOCKOUT_MAX_ATTEMPTS = 5
_LOCKOUT_TTL = 15 * 60  # 15 minutes
_JTI_BLACKLIST_PREFIX = "jti:blacklist:"


class AuthRepository:
    """SQL queries for auth user operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_email(self, email: str) -> User | None:
        """Find a user by email address."""
        result = await self._session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def create_user(self, user: User) -> User | None:
        """Persist a new user. Returns None if email already exists (IntegrityError)."""
        self._session.add(user)
        try:
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            logger.warning("AUDIT: action=register_duplicate")
            return None
        await self._session.refresh(user)
        return user

    async def update_user(self, user: User) -> User:
        """Commit pending changes to a user and refresh."""
        await self._session.commit()
        await self._session.refresh(user)
        return user


class TokenRepository:
    """Redis operations for lockout and JTI blacklist."""

    def __init__(self, cache: RedisCache) -> None:
        self._cache = cache

    async def is_locked_out(self, email: str) -> bool:
        """Check if account is locked due to repeated login failures."""
        raw = await self._cache.raw_get(f"{_LOCKOUT_PREFIX}{email}")
        return raw is not None and int(raw) >= _LOCKOUT_MAX_ATTEMPTS

    async def record_failed_login(self, email: str) -> None:
        """Increment failed login counter for the account."""
        key = f"{_LOCKOUT_PREFIX}{email}"
        raw = await self._cache.raw_get(key)
        count = int(raw) + 1 if raw is not None else 1
        await self._cache.raw_setex(key, _LOCKOUT_TTL, str(count))

    async def clear_login_failures(self, email: str) -> None:
        """Reset failed login counter on successful login."""
        # No raw_delete on RedisCache; access internal client directly
        await self._cache._redis.delete(f"{_LOCKOUT_PREFIX}{email}")  # type: ignore[union-attr] # _redis is set after connect()

    async def blacklist_jti(self, jti: str, ttl: int) -> None:
        """Add a JTI to the blacklist with a TTL."""
        await self._cache.raw_setex(f"{_JTI_BLACKLIST_PREFIX}{jti}", ttl, "1")

    async def is_jti_blacklisted(self, jti: str) -> bool:
        """Check if a JTI has been blacklisted (revoked)."""
        raw = await self._cache.raw_get(f"{_JTI_BLACKLIST_PREFIX}{jti}")
        return raw is not None

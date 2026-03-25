"""Auth repository -- all SQL and Redis I/O for authentication."""

import logging

from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import ResponseError as RedisResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import User
from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

_REDIS_UNAVAILABLE = (RedisConnectionError, RedisTimeoutError, RedisResponseError)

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
    """Redis operations for lockout and JTI blacklist.

    Security-critical reads (is_jti_blacklisted, is_locked_out) use fail-closed
    defaults: if Redis is unavailable, assume the restrictive case (token is
    revoked, account is locked). This prevents security bypass during Redis outages.
    """

    def __init__(self, cache: RedisCache) -> None:
        self._cache = cache

    async def is_locked_out(self, email: str) -> bool:
        """Check if account is locked due to repeated login failures.

        Fail-closed: returns True if Redis is unavailable.
        """
        try:
            raw = await self._cache.raw_get(f"{_LOCKOUT_PREFIX}{email}")
        except _REDIS_UNAVAILABLE as exc:
            logger.warning("Redis unavailable, fail-closed lockout check: %s", exc)
            return True
        return raw is not None and int(raw) >= _LOCKOUT_MAX_ATTEMPTS

    async def record_failed_login(self, email: str) -> None:
        """Increment failed login counter for the account.

        Best-effort: logs WARNING if Redis is unavailable.
        """
        try:
            key = f"{_LOCKOUT_PREFIX}{email}"
            raw = await self._cache.raw_get(key)
            count = int(raw) + 1 if raw is not None else 1
            await self._cache.raw_setex(key, _LOCKOUT_TTL, str(count))
        except _REDIS_UNAVAILABLE as exc:
            logger.warning("Redis unavailable, cannot record failed login for %s: %s", email, exc)

    async def clear_login_failures(self, email: str) -> None:
        """Reset failed login counter on successful login.

        Best-effort: logs WARNING if Redis is unavailable.
        """
        try:
            await self._cache._redis.delete(f"{_LOCKOUT_PREFIX}{email}")  # type: ignore[union-attr] # _redis is set after connect()
        except _REDIS_UNAVAILABLE as exc:
            logger.warning("Redis unavailable, cannot clear login failures for %s: %s", email, exc)

    async def blacklist_jti(self, jti: str, ttl: int) -> None:
        """Add a JTI to the blacklist with a TTL.

        Logs CRITICAL if Redis is unavailable -- a revoked token will not be
        recorded and could be reused until its natural expiry.
        """
        try:
            await self._cache.raw_setex(f"{_JTI_BLACKLIST_PREFIX}{jti}", ttl, "1")
        except _REDIS_UNAVAILABLE as exc:
            logger.critical(
                "Redis unavailable, CANNOT blacklist JTI %s (revoked token not recorded): %s",
                jti,
                exc,
            )

    async def is_jti_blacklisted(self, jti: str) -> bool:
        """Check if a JTI has been blacklisted (revoked).

        Fail-closed: returns True if Redis is unavailable.
        """
        try:
            raw = await self._cache.raw_get(f"{_JTI_BLACKLIST_PREFIX}{jti}")
        except _REDIS_UNAVAILABLE as exc:
            logger.warning("Redis unavailable, fail-closed JTI blacklist check: %s", exc)
            return True
        return raw is not None

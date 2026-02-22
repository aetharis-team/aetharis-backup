"""Redis-based usage tracking for tier quota enforcement."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from backend.core.quotas import get_quota

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = logging.getLogger(__name__)

_DAILY_TTL = 2 * 86400  # 2 days
_MONTHLY_TTL = 35 * 86400  # 35 days
_PREFIX = "aetharis:usage"


class UsageTracker:
    """Track per-user, per-module API usage with Redis counters."""

    def __init__(self, redis: Redis) -> None:  # type: ignore[type-arg]
        self._redis = redis

    def _daily_key(self, user_id: str, module: str) -> str:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        return f"{_PREFIX}:{user_id}:{module}:{today}"

    def _monthly_key(self, user_id: str, module: str) -> str:
        month = datetime.now(UTC).strftime("%Y-%m")
        return f"{_PREFIX}:{user_id}:{module}:{month}"

    async def increment(self, user_id: str, module: str) -> None:
        """Increment daily and monthly counters for a user/module."""
        try:
            daily_key = self._daily_key(user_id, module)
            monthly_key = self._monthly_key(user_id, module)

            await self._redis.incr(daily_key)
            await self._redis.expire(daily_key, _DAILY_TTL)

            await self._redis.incr(monthly_key)
            await self._redis.expire(monthly_key, _MONTHLY_TTL)
        except Exception:
            logger.warning("Failed to increment usage for %s/%s", user_id, module)

    async def get_usage(self, user_id: str, module: str) -> dict[str, int]:
        """Return current daily and monthly usage counts."""
        daily_key = self._daily_key(user_id, module)
        monthly_key = self._monthly_key(user_id, module)

        daily_raw = await self._redis.get(daily_key)
        monthly_raw = await self._redis.get(monthly_key)

        return {
            "daily": int(daily_raw) if daily_raw else 0,
            "monthly": int(monthly_raw) if monthly_raw else 0,
        }

    async def check_and_increment(self, user_id: str, module: str, role: str) -> bool:
        """Atomically check quota and increment if allowed. Returns True if allowed."""
        quota = get_quota(role, module)
        if quota is None:
            return False

        # Unlimited (-1) means always allowed
        if quota.daily_requests == -1 and quota.monthly_requests == -1:
            await self.increment(user_id, module)
            return True

        daily_key = self._daily_key(user_id, module)
        monthly_key = self._monthly_key(user_id, module)

        try:
            # Increment daily counter
            daily_count = await self._redis.incr(daily_key)
            await self._redis.expire(daily_key, _DAILY_TTL)
        except Exception:
            logger.warning("Redis error checking quota for %s/%s, failing closed", user_id, module)
            return False

        if quota.daily_requests >= 0 and daily_count > quota.daily_requests:
            await self._redis.decr(daily_key)
            return False

        try:
            # Increment monthly counter
            monthly_count = await self._redis.incr(monthly_key)
            await self._redis.expire(monthly_key, _MONTHLY_TTL)
        except Exception:
            # Rollback daily since monthly failed
            await self._redis.decr(daily_key)
            logger.warning(
                "Redis error on monthly quota for %s/%s, failing closed", user_id, module
            )
            return False

        if quota.monthly_requests >= 0 and monthly_count > quota.monthly_requests:
            await self._redis.decr(monthly_key)
            await self._redis.decr(daily_key)
            return False

        return True

    async def check_quota(self, user_id: str, module: str, role: str) -> bool:
        """Check if user is within quota limits (read-only). Returns True if allowed."""
        quota = get_quota(role, module)
        if quota is None:
            return False

        if quota.daily_requests == -1 and quota.monthly_requests == -1:
            return True

        try:
            usage = await self.get_usage(user_id, module)
        except Exception:
            logger.warning("Redis error checking quota for %s/%s, failing closed", user_id, module)
            return False

        if quota.daily_requests >= 0 and usage["daily"] > quota.daily_requests:
            return False
        return not (quota.monthly_requests >= 0 and usage["monthly"] > quota.monthly_requests)

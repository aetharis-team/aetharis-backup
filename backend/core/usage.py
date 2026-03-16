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

# Lua script for atomic quota check + increment.
# Returns 1 if allowed, 0 if quota exceeded.
# All incr/decr happen inside a single Redis EVAL (atomic, no race window).
_CHECK_AND_INCREMENT_LUA = """
local daily_key = KEYS[1]
local monthly_key = KEYS[2]
local daily_limit = tonumber(ARGV[1])
local monthly_limit = tonumber(ARGV[2])
local daily_ttl = tonumber(ARGV[3])
local monthly_ttl = tonumber(ARGV[4])

local daily_count = redis.call('INCR', daily_key)
redis.call('EXPIRE', daily_key, daily_ttl)

if daily_limit >= 0 and daily_count > daily_limit then
    redis.call('DECR', daily_key)
    return 0
end

local monthly_count = redis.call('INCR', monthly_key)
redis.call('EXPIRE', monthly_key, monthly_ttl)

if monthly_limit >= 0 and monthly_count > monthly_limit then
    redis.call('DECR', monthly_key)
    redis.call('DECR', daily_key)
    return 0
end

return 1
"""


class UsageTracker:
    """Track per-user, per-module API usage with Redis counters."""

    def __init__(self, redis: Redis) -> None:  # type: ignore[type-arg]  # redis-py generic not fully typed
        self._redis = redis

    def _daily_key(self, user_id: str, module: str) -> str:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        return f"{_PREFIX}:{user_id}:{module}:{today}"

    def _monthly_key(self, user_id: str, module: str) -> str:
        month = datetime.now(UTC).strftime("%Y-%m")
        return f"{_PREFIX}:{user_id}:{module}:{month}"

    async def increment(self, user_id: str, module: str) -> None:
        """Increment daily and monthly counters for a user/module.

        Uses a Redis pipeline (MULTI/EXEC) so all 4 commands are atomic.
        A connection drop mid-pipeline rolls back all commands, preventing
        orphan keys with no TTL.
        """
        try:
            daily_key = self._daily_key(user_id, module)
            monthly_key = self._monthly_key(user_id, module)

            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.incr(daily_key)
                pipe.expire(daily_key, _DAILY_TTL)
                pipe.incr(monthly_key)
                pipe.expire(monthly_key, _MONTHLY_TTL)
                await pipe.execute()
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
        """Atomically check quota and increment if allowed. Returns True if allowed.

        Uses a Redis Lua script to ensure the incr-check-rollback sequence is atomic,
        preventing race conditions under concurrent requests.
        """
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
            # Redis EVAL executes Lua atomically -- no race window between
            # incr and check, and decr rollbacks cannot fail independently.
            result = await self._redis.eval(  # type: ignore[union-attr]  # _redis checked via enabled property
                _CHECK_AND_INCREMENT_LUA,
                2,
                daily_key,
                monthly_key,
                quota.daily_requests,
                quota.monthly_requests,
                _DAILY_TTL,
                _MONTHLY_TTL,
            )
            return bool(result)
        except Exception:
            logger.warning("Redis error checking quota for %s/%s, failing closed", user_id, module)
            return False

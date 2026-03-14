"""Async Redis cache with key prefixing, stale fallback, and stats."""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from redis.asyncio import Redis


class RedisCache:
    """Async Redis cache layer.

    Keys are stored as ``<prefix>:<source>:<key>``.
    Each entry wraps the value in a JSON envelope with ``_expires_at``
    metadata so the caller can opt in to stale reads while the Redis
    TTL is set to 2x the logical TTL.
    """

    def __init__(self, redis: Redis, prefix: str = "aetharis") -> None:  # type: ignore[type-arg]  # redis-py generic not fully typed
        self._redis = redis
        self._prefix = prefix
        self._hits = 0
        self._misses = 0
        self._sets = 0

    def _make_key(self, source: str, key: str) -> str:
        return f"{self._prefix}:{source}:{key}"

    async def get(self, source: str, key: str, *, allow_stale: bool = False) -> Any | None:
        """Return cached value, or ``None`` if missing / logically expired.

        When *allow_stale* is ``True``, a logically-expired but
        physically-present entry is still returned.
        """
        raw = await self._redis.get(self._make_key(source, key))
        if raw is None:
            self._misses += 1
            return None

        payload = json.loads(raw)
        value = payload.get("_value")
        expires_at = payload.get("_expires_at", 0)

        if not allow_stale and time.time() > expires_at:
            self._misses += 1
            return None

        self._hits += 1
        return value

    async def set(self, source: str, key: str, value: Any, *, ttl: int) -> None:
        """Store *value* with a logical TTL (seconds).

        The Redis TTL is 2x to support stale reads.
        """
        payload = {
            "_value": value,
            "_expires_at": time.time() + ttl,
        }
        redis_ttl = ttl * 2
        await self._redis.set(
            self._make_key(source, key),
            json.dumps(payload),
            ex=redis_ttl,
        )
        self._sets += 1

    async def raw_get(self, key: str) -> bytes | None:
        """Get raw value by full key (no prefix, no envelope)."""
        return await self._redis.get(key)

    async def raw_setex(self, key: str, ttl: int, value: str) -> None:
        """Set raw value with TTL (no prefix, no envelope)."""
        await self._redis.setex(key, ttl, value)

    async def delete(self, source: str, key: str) -> None:
        """Remove a single key."""
        await self._redis.delete(self._make_key(source, key))

    async def delete_pattern(self, source: str, pattern: str) -> None:
        """Remove all keys matching ``<prefix>:<source>:<pattern>``."""
        full_pattern = f"{self._prefix}:{source}:{pattern}"
        keys: list[bytes] = []
        async for k in self._redis.scan_iter(match=full_pattern):
            keys.append(k)
        if keys:
            await self._redis.delete(*keys)

    async def get_or_set(
        self,
        source: str,
        key: str,
        factory: Callable[[], Awaitable[Any]],
        *,
        ttl: int,
        allow_stale: bool = False,
    ) -> Any:
        """Cache-aside: return cached value or call *factory* and cache it.

        When *allow_stale* is ``True`` and the factory raises, fall back
        to a stale cached value if one exists.
        """
        value = await self.get(source, key)
        if value is not None:
            return value

        try:
            value = await factory()
        except Exception:
            if allow_stale:
                stale = await self.get(source, key, allow_stale=True)
                if stale is not None:
                    self._misses -= 1  # undo initial miss: stale fallback is a hit
                    return stale
            raise

        await self.set(source, key, value, ttl=ttl)
        return value

    def stats(self) -> dict[str, int]:
        """Return cache hit/miss/set counters."""
        return {"hits": self._hits, "misses": self._misses, "sets": self._sets}

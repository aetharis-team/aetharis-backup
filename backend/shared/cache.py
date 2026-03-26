"""Async Redis cache with key prefixing, stale fallback, and stats."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import ResponseError as RedisResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from redis.asyncio import Redis

    from backend.shared.schemas import DataProvenance

logger = logging.getLogger(__name__)

# Exceptions that indicate Redis is unavailable (transient infrastructure failure).
_REDIS_UNAVAILABLE = (RedisConnectionError, RedisTimeoutError, RedisResponseError)


_MISSING = object()


@dataclass(frozen=True, slots=True)
class CacheResult:
    """A cache lookup result bundled with provenance metadata."""

    value: Any
    provenance: DataProvenance | None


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

    async def _safe_redis_call(self, coro: Any, *, default: Any = None) -> Any:
        """Await a Redis coroutine, returning *default* if Redis is unavailable.

        Catches transient Redis errors (connection refused, timeout, server error)
        so that callers degrade gracefully instead of crashing.
        """
        try:
            return await coro
        except _REDIS_UNAVAILABLE as exc:
            logger.warning("Redis unavailable (degraded mode): %s", exc)
            return default

    async def get(
        self, source: str, key: str, *, allow_stale: bool = False, _sentinel: bool = False
    ) -> Any:
        """Return cached value, or ``None`` if missing / logically expired.

        When *allow_stale* is ``True``, a logically-expired but
        physically-present entry is still returned.

        When *_sentinel* is ``True`` (internal use), returns ``_MISSING``
        instead of ``None`` for actual cache misses, allowing callers to
        distinguish a cached ``None`` from a miss.
        """
        miss = _MISSING if _sentinel else None
        raw = await self._safe_redis_call(self._redis.get(self._make_key(source, key)))
        if raw is None:
            self._misses += 1
            return miss

        payload = json.loads(raw)
        value = payload.get("_value")
        expires_at = payload.get("_expires_at", 0)

        if not allow_stale and time.time() > expires_at:
            self._misses += 1
            return miss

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
        result = await self._safe_redis_call(
            self._redis.set(self._make_key(source, key), json.dumps(payload), ex=redis_ttl)
        )
        if result is not None:
            self._sets += 1

    async def raw_get(self, key: str) -> bytes | None:
        """Get raw value by full key (no prefix, no envelope).

        NOT wrapped by _safe_redis_call -- callers (auth, rate limiting) must
        handle Redis failures themselves with appropriate fail-closed/open logic.
        """
        return await self._redis.get(key)

    async def raw_setex(self, key: str, ttl: int, value: str) -> None:
        """Set raw value with TTL (no prefix, no envelope).

        NOT wrapped by _safe_redis_call -- see raw_get docstring.
        """
        await self._redis.setex(key, ttl, value)

    async def delete(self, source: str, key: str) -> None:
        """Remove a single key."""
        await self._safe_redis_call(self._redis.delete(self._make_key(source, key)))

    async def delete_pattern(self, source: str, pattern: str) -> None:
        """Remove all keys matching ``<prefix>:<source>:<pattern>``."""
        full_pattern = f"{self._prefix}:{source}:{pattern}"
        try:
            keys: list[bytes] = []
            async for k in self._redis.scan_iter(match=full_pattern):
                keys.append(k)
            if keys:
                await self._redis.delete(*keys)
        except _REDIS_UNAVAILABLE as exc:
            logger.warning("Redis unavailable (degraded mode): %s", exc)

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
        value = await self.get(source, key, _sentinel=True)
        if value is not _MISSING:
            return value

        try:
            value = await factory()
        except Exception:
            if allow_stale:
                stale = await self.get(source, key, allow_stale=True, _sentinel=True)
                if stale is not _MISSING:
                    self._misses -= 1  # undo initial miss: stale fallback is a hit
                    return stale
            raise

        await self.set(source, key, value, ttl=ttl)
        return value

    async def get_with_provenance(
        self, source: str, key: str, *, allow_stale: bool = False, ttl: int
    ) -> CacheResult:
        """Return cached value with provenance metadata.

        Like :meth:`get` but returns a :class:`CacheResult` with a
        :class:`DataProvenance` describing the cache entry's origin and freshness.

        *ttl* is the logical TTL used when the entry was stored; it is
        needed to back-compute ``fetched_at`` from the stored ``_expires_at``.

        Returns ``CacheResult(value=None, provenance=None)`` on a cache miss.
        """
        from backend.shared.schemas import DataProvenance

        raw = await self._safe_redis_call(self._redis.get(self._make_key(source, key)))
        if raw is None:
            self._misses += 1
            return CacheResult(value=None, provenance=None)

        payload = json.loads(raw)
        value = payload.get("_value")
        expires_at = payload.get("_expires_at", 0)
        now = time.time()

        is_expired = now > expires_at
        if not allow_stale and is_expired:
            self._misses += 1
            return CacheResult(value=None, provenance=None)

        self._hits += 1

        fetched_at_ts = expires_at - ttl
        fetched_at = datetime.fromtimestamp(fetched_at_ts, tz=UTC)
        cache_age_seconds = max(0, int(now - fetched_at_ts))

        from backend.shared.schemas import resolve_attribution

        provenance = DataProvenance(
            source=source,
            fetched_at=fetched_at,
            cache_age_seconds=cache_age_seconds,
            is_stale=is_expired,
            attribution=resolve_attribution(source),
        )
        return CacheResult(value=value, provenance=provenance)

    async def get_or_set_with_provenance(
        self,
        source: str,
        key: str,
        factory: Callable[[], Awaitable[Any]],
        *,
        ttl: int,
        allow_stale: bool = False,
    ) -> CacheResult:
        """Cache-aside returning a :class:`CacheResult` with provenance.

        Like :meth:`get_or_set` but bundles a :class:`DataProvenance`
        describing whether the value came from cache or a fresh fetch.
        """
        from backend.shared.schemas import DataProvenance

        result = await self.get_with_provenance(source, key, allow_stale=False, ttl=ttl)
        if result.value is not None:
            return result

        try:
            value = await factory()
        except Exception:
            if allow_stale:
                stale_result = await self.get_with_provenance(
                    source, key, allow_stale=True, ttl=ttl
                )
                if stale_result.value is not None:
                    self._misses -= 1  # undo initial miss: stale fallback is a hit
                    return stale_result
            raise

        await self.set(source, key, value, ttl=ttl)

        from backend.shared.schemas import resolve_attribution

        provenance = DataProvenance(
            source=source,
            fetched_at=datetime.now(UTC),
            cache_age_seconds=0,
            is_stale=False,
            attribution=resolve_attribution(source),
        )
        return CacheResult(value=value, provenance=provenance)

    def stats(self) -> dict[str, int]:
        """Return cache hit/miss/set counters."""
        return {"hits": self._hits, "misses": self._misses, "sets": self._sets}

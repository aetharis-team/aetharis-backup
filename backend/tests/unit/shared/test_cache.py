"""Tests for RedisCache (backend.shared.cache)."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis
from redis.exceptions import ConnectionError as RedisConnectionError

from backend.shared.cache import RedisCache

pytestmark = pytest.mark.unit


@pytest.fixture
async def fake_redis():
    """In-memory Redis for testing."""
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    """RedisCache backed by fakeredis."""
    return RedisCache(redis=fake_redis, prefix="aetharis")


class TestGetSet:
    """get/set with TTL."""

    async def test_set_and_get(self, cache: RedisCache) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        result = await cache.get("vizier", "star_42")
        assert result == {"mag": 12.5}

    async def test_get_returns_none_if_absent(self, cache: RedisCache) -> None:
        result = await cache.get("vizier", "no_such_key")
        assert result is None

    async def test_get_returns_none_if_expired(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=1)
        # Simulate expiry: delete the key to mimic TTL expiry
        # fakeredis supports real TTL but we use a short approach
        raw_key = "aetharis:vizier:star_42"
        await fake_redis.delete(raw_key)
        result = await cache.get("vizier", "star_42")
        assert result is None

    async def test_set_complex_data(self, cache: RedisCache) -> None:
        data = {"sources": [1, 2, 3], "nested": {"a": True}, "count": 0}
        await cache.set("test", "complex", data, ttl=60)
        result = await cache.get("test", "complex")
        assert result == data


class TestDelete:
    """delete and delete_pattern."""

    async def test_delete_removes_key(self, cache: RedisCache) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        await cache.delete("vizier", "star_42")
        result = await cache.get("vizier", "star_42")
        assert result is None

    async def test_delete_nonexistent_key_does_not_raise(self, cache: RedisCache) -> None:
        await cache.delete("vizier", "nonexistent")

    async def test_delete_pattern(self, cache: RedisCache) -> None:
        await cache.set("vizier", "star_1", {"mag": 1.0}, ttl=60)
        await cache.set("vizier", "star_2", {"mag": 2.0}, ttl=60)
        await cache.set("spacetrack", "obj_1", {"id": 1}, ttl=60)
        await cache.delete_pattern("vizier", "*")
        assert await cache.get("vizier", "star_1") is None
        assert await cache.get("vizier", "star_2") is None
        assert await cache.get("spacetrack", "obj_1") == {"id": 1}


class TestGetOrSet:
    """Cache-aside pattern."""

    async def test_get_or_set_cache_hit(self, cache: RedisCache) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        factory = AsyncMock(return_value={"mag": 99.0})
        result = await cache.get_or_set("vizier", "star_42", factory, ttl=60)
        assert result == {"mag": 12.5}
        factory.assert_not_called()

    async def test_get_or_set_cache_miss(self, cache: RedisCache) -> None:
        factory = AsyncMock(return_value={"mag": 12.5})
        result = await cache.get_or_set("vizier", "star_42", factory, ttl=60)
        assert result == {"mag": 12.5}
        factory.assert_called_once()
        # Verify it was cached
        cached = await cache.get("vizier", "star_42")
        assert cached == {"mag": 12.5}

    async def test_get_or_set_factory_exception_propagates(self, cache: RedisCache) -> None:
        factory = AsyncMock(side_effect=ValueError("network error"))
        with pytest.raises(ValueError, match="network error"):
            await cache.get_or_set("vizier", "star_42", factory, ttl=60)


class TestStaleCache:
    """Fallback on stale cache when allow_stale=True."""

    async def test_get_stale_returns_data_after_logical_expiry(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        # Manually set _expires_at to past to simulate logical expiry
        raw_key = "aetharis:vizier:star_42"
        raw = await fake_redis.get(raw_key)
        payload = json.loads(raw)  # type: ignore[arg-type]
        payload["_expires_at"] = 0  # epoch 0 = long past
        await fake_redis.set(raw_key, json.dumps(payload))
        # Normal get returns None (logically expired)
        result = await cache.get("vizier", "star_42")
        assert result is None
        # But allow_stale returns the data
        result = await cache.get("vizier", "star_42", allow_stale=True)
        assert result == {"mag": 12.5}

    async def test_get_or_set_falls_back_to_stale(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        # Expire logically
        raw_key = "aetharis:vizier:star_42"
        raw = await fake_redis.get(raw_key)
        payload = json.loads(raw)  # type: ignore[arg-type]
        payload["_expires_at"] = 0
        await fake_redis.set(raw_key, json.dumps(payload))
        # Factory fails -- should fall back to stale
        factory = AsyncMock(side_effect=ValueError("network down"))
        result = await cache.get_or_set("vizier", "star_42", factory, ttl=60, allow_stale=True)
        assert result == {"mag": 12.5}

    async def test_get_or_set_no_stale_raises(self, cache: RedisCache) -> None:
        factory = AsyncMock(side_effect=ValueError("network down"))
        with pytest.raises(ValueError, match="network down"):
            await cache.get_or_set("vizier", "star_42", factory, ttl=60, allow_stale=True)


class TestKeyPrefixing:
    """Keys are prefixed as aetharis:<source>:<key>."""

    async def test_key_format(self, cache: RedisCache, fake_redis: FakeRedis) -> None:
        await cache.set("vizier", "gaia_123", {"ra": 1.0}, ttl=60)
        raw = await fake_redis.get("aetharis:vizier:gaia_123")
        assert raw is not None

    async def test_different_sources_isolated(self, cache: RedisCache) -> None:
        await cache.set("vizier", "key1", {"from": "vizier"}, ttl=60)
        await cache.set("spacetrack", "key1", {"from": "spacetrack"}, ttl=60)
        assert (await cache.get("vizier", "key1")) == {"from": "vizier"}
        assert (await cache.get("spacetrack", "key1")) == {"from": "spacetrack"}


class TestJsonSerialization:
    """JSON round-trip."""

    async def test_list_data(self, cache: RedisCache) -> None:
        await cache.set("test", "list", [1, 2, 3], ttl=60)
        assert await cache.get("test", "list") == [1, 2, 3]

    async def test_string_data(self, cache: RedisCache) -> None:
        await cache.set("test", "str", "hello", ttl=60)
        assert await cache.get("test", "str") == "hello"

    async def test_numeric_data(self, cache: RedisCache) -> None:
        await cache.set("test", "num", 42, ttl=60)
        assert await cache.get("test", "num") == 42

    async def test_null_data(self, cache: RedisCache) -> None:
        await cache.set("test", "null", None, ttl=60)
        assert await cache.get("test", "null") is None


class TestRawAccess:
    """F-170: raw_get/raw_setex bypass envelope and prefix."""

    async def test_regression_F170_raw_setex_and_get(self, cache: RedisCache) -> None:
        """raw_setex stores plain value, raw_get retrieves it without envelope."""
        await cache.raw_setex("jti:blacklist:abc123", 300, "1")
        result = await cache.raw_get("jti:blacklist:abc123")
        assert result == b"1"

    async def test_raw_get_missing_returns_none(self, cache: RedisCache) -> None:
        result = await cache.raw_get("nonexistent:key")
        assert result is None


class TestStats:
    """Cache statistics: hits, misses, sets."""

    async def test_stats_initial(self, cache: RedisCache) -> None:
        stats = cache.stats()
        assert stats == {"hits": 0, "misses": 0, "sets": 0}

    async def test_stats_after_operations(self, cache: RedisCache) -> None:
        await cache.set("test", "k", {"v": 1}, ttl=60)
        await cache.get("test", "k")  # hit
        await cache.get("test", "missing")  # miss
        stats = cache.stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["sets"] == 1


class TestRedisFailure:
    """INFRA-1: RedisCache must degrade gracefully when Redis is down.

    Wrapped methods (get, set, delete, delete_pattern, get_or_set) should
    return safe defaults instead of propagating Redis exceptions.
    Raw methods (raw_get, raw_setex) must propagate -- callers handle their own errors.
    """

    @pytest.fixture
    def broken_cache(self) -> RedisCache:
        """RedisCache whose underlying Redis raises ConnectionError on every call."""
        broken_redis = AsyncMock()
        err = RedisConnectionError("Connection refused")
        broken_redis.get = AsyncMock(side_effect=err)
        broken_redis.set = AsyncMock(side_effect=err)
        broken_redis.delete = AsyncMock(side_effect=err)
        broken_redis.setex = AsyncMock(side_effect=err)

        # scan_iter is an async iterator, so we mock __aiter__ to raise
        async def _broken_scan_iter(**kwargs):
            raise err
            yield  # makes this an async generator that raises immediately

        broken_redis.scan_iter = _broken_scan_iter
        return RedisCache(redis=broken_redis, prefix="aetharis")

    async def test_get_returns_none_on_redis_failure(self, broken_cache: RedisCache) -> None:
        result = await broken_cache.get("vizier", "star_42")
        assert result is None

    async def test_get_stale_returns_none_on_redis_failure(self, broken_cache: RedisCache) -> None:
        result = await broken_cache.get("vizier", "star_42", allow_stale=True)
        assert result is None

    async def test_set_is_noop_on_redis_failure(self, broken_cache: RedisCache) -> None:
        """Should not raise when Redis is down."""
        await broken_cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)

    async def test_delete_is_noop_on_redis_failure(self, broken_cache: RedisCache) -> None:
        """Should not raise when Redis is down."""
        await broken_cache.delete("vizier", "star_42")

    async def test_delete_pattern_is_noop_on_redis_failure(self, broken_cache: RedisCache) -> None:
        """Should not raise when Redis is down."""
        await broken_cache.delete_pattern("vizier", "*")

    async def test_get_or_set_calls_factory_on_redis_failure(
        self, broken_cache: RedisCache
    ) -> None:
        """When Redis is down, get_or_set should still call factory and return its result."""
        factory = AsyncMock(return_value={"mag": 12.5})
        result = await broken_cache.get_or_set("vizier", "star_42", factory, ttl=60)
        assert result == {"mag": 12.5}
        factory.assert_called_once()

    async def test_get_or_set_factory_fails_no_stale_on_redis_failure(
        self, broken_cache: RedisCache
    ) -> None:
        """When Redis is down AND factory fails, the factory exception propagates."""
        factory = AsyncMock(side_effect=ValueError("network down"))
        with pytest.raises(ValueError, match="network down"):
            await broken_cache.get_or_set("vizier", "star_42", factory, ttl=60, allow_stale=True)

    async def test_raw_get_propagates_redis_failure(self, broken_cache: RedisCache) -> None:
        """raw_get must NOT be wrapped -- callers need the error for fail-closed logic."""
        with pytest.raises(RedisConnectionError):
            await broken_cache.raw_get("jti:blacklist:abc123")

    async def test_raw_setex_propagates_redis_failure(self, broken_cache: RedisCache) -> None:
        """raw_setex must NOT be wrapped -- callers need the error for fail-closed logic."""
        with pytest.raises(RedisConnectionError):
            await broken_cache.raw_setex("jti:blacklist:abc123", 300, "1")

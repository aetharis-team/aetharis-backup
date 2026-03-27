"""Tests for RedisCache provenance methods (get_with_provenance, get_or_set_with_provenance)."""

from __future__ import annotations

import json
import time
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis
from redis.exceptions import ConnectionError as RedisConnectionError

from backend.shared.cache import CacheResult, RedisCache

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


class TestGetWithProvenance:
    """get_with_provenance returns CacheResult with provenance metadata."""

    async def test_cache_miss_returns_none_value_and_provenance(self, cache: RedisCache) -> None:
        result = await cache.get_with_provenance("vizier", "missing", ttl=60)
        assert isinstance(result, CacheResult)
        assert result.value is None
        assert result.provenance is None

    async def test_cache_hit_returns_value_and_provenance(self, cache: RedisCache) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=3600)
        result = await cache.get_with_provenance("vizier", "star_42", ttl=3600)
        assert result.value == {"mag": 12.5}
        assert result.provenance is not None
        assert result.provenance.source == "vizier"
        assert result.provenance.is_stale is False
        assert result.provenance.cache_age_seconds is not None
        assert result.provenance.cache_age_seconds >= 0
        assert result.provenance.fetched_at is not None

    async def test_stale_hit_with_allow_stale(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        # Force logical expiry
        raw_key = "aetharis:vizier:star_42"
        raw = await fake_redis.get(raw_key)
        payload = json.loads(raw)  # type: ignore[arg-type]
        payload["_expires_at"] = time.time() - 100  # expired 100s ago
        await fake_redis.set(raw_key, json.dumps(payload))

        # Without allow_stale: cache miss
        result = await cache.get_with_provenance("vizier", "star_42", ttl=60)
        assert result.value is None
        assert result.provenance is None

        # With allow_stale: stale hit
        result = await cache.get_with_provenance("vizier", "star_42", allow_stale=True, ttl=60)
        assert result.value == {"mag": 12.5}
        assert result.provenance is not None
        assert result.provenance.is_stale is True
        assert result.provenance.cache_age_seconds is not None
        assert result.provenance.cache_age_seconds > 100

    async def test_provenance_fetched_at_is_computed_from_expires_at(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        ttl = 3600
        now = time.time()
        # Set entry with known _expires_at
        payload = {"_value": {"data": 1}, "_expires_at": now + ttl}
        raw_key = "aetharis:test:key1"
        await fake_redis.set(raw_key, json.dumps(payload), ex=ttl * 2)

        result = await cache.get_with_provenance("test", "key1", ttl=ttl)
        assert result.provenance is not None
        assert result.provenance.fetched_at is not None
        # fetched_at should be approximately now
        delta = abs(result.provenance.fetched_at.timestamp() - now)
        assert delta < 2  # within 2 seconds tolerance

    async def test_redis_failure_returns_miss(self) -> None:
        broken_redis = AsyncMock()
        broken_redis.get = AsyncMock(side_effect=RedisConnectionError("Connection refused"))
        broken_cache = RedisCache(redis=broken_redis, prefix="aetharis")

        result = await broken_cache.get_with_provenance("vizier", "star_42", ttl=60)
        assert result.value is None
        assert result.provenance is None


class TestGetOrSetWithProvenance:
    """get_or_set_with_provenance returns CacheResult with provenance."""

    async def test_cache_hit_returns_cached_provenance(self, cache: RedisCache) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=3600)
        factory = AsyncMock(return_value={"mag": 99.0})
        result = await cache.get_or_set_with_provenance("vizier", "star_42", factory, ttl=3600)
        assert result.value == {"mag": 12.5}
        assert result.provenance is not None
        assert result.provenance.is_stale is False
        assert result.provenance.cache_age_seconds is not None
        assert result.provenance.cache_age_seconds >= 0
        factory.assert_not_called()

    async def test_cache_miss_calls_factory_and_returns_fresh_provenance(
        self, cache: RedisCache
    ) -> None:
        factory = AsyncMock(return_value={"mag": 12.5})
        result = await cache.get_or_set_with_provenance("vizier", "star_42", factory, ttl=3600)
        assert result.value == {"mag": 12.5}
        assert result.provenance is not None
        assert result.provenance.source == "vizier"
        assert result.provenance.cache_age_seconds == 0
        assert result.provenance.is_stale is False
        assert result.provenance.fetched_at is not None
        factory.assert_called_once()

        # Verify it was cached for subsequent reads
        cached = await cache.get("vizier", "star_42")
        assert cached == {"mag": 12.5}

    async def test_factory_fails_falls_back_to_stale(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        # Force logical expiry
        raw_key = "aetharis:vizier:star_42"
        raw = await fake_redis.get(raw_key)
        payload = json.loads(raw)  # type: ignore[arg-type]
        payload["_expires_at"] = time.time() - 100
        await fake_redis.set(raw_key, json.dumps(payload))

        factory = AsyncMock(side_effect=ValueError("network down"))
        result = await cache.get_or_set_with_provenance(
            "vizier", "star_42", factory, ttl=60, allow_stale=True
        )
        assert result.value == {"mag": 12.5}
        assert result.provenance is not None
        assert result.provenance.is_stale is True

    async def test_factory_fails_no_stale_raises(self, cache: RedisCache) -> None:
        factory = AsyncMock(side_effect=ValueError("network down"))
        with pytest.raises(ValueError, match="network down"):
            await cache.get_or_set_with_provenance(
                "vizier", "star_42", factory, ttl=60, allow_stale=True
            )

    async def test_factory_fails_stale_not_allowed_raises(
        self, cache: RedisCache, fake_redis: FakeRedis
    ) -> None:
        await cache.set("vizier", "star_42", {"mag": 12.5}, ttl=60)
        # Force logical expiry
        raw_key = "aetharis:vizier:star_42"
        raw = await fake_redis.get(raw_key)
        payload = json.loads(raw)  # type: ignore[arg-type]
        payload["_expires_at"] = time.time() - 100
        await fake_redis.set(raw_key, json.dumps(payload))

        factory = AsyncMock(side_effect=ValueError("network down"))
        with pytest.raises(ValueError, match="network down"):
            await cache.get_or_set_with_provenance(
                "vizier", "star_42", factory, ttl=60, allow_stale=False
            )


class TestCacheResult:
    """CacheResult dataclass."""

    def test_frozen(self) -> None:
        result = CacheResult(value=42, provenance=None)
        with pytest.raises(AttributeError):
            result.value = 99  # type: ignore[misc]

    def test_slots(self) -> None:
        result = CacheResult(value=42, provenance=None)
        assert not hasattr(result, "__dict__")

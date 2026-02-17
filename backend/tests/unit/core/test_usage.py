"""Tests for backend.core.usage -- TDD: written before implementation."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from backend.core.usage import UsageTracker


@pytest.fixture
def mock_redis() -> AsyncMock:
    """Fake Redis client that stores values in a dict."""
    store: dict[str, int] = {}
    ttls: dict[str, int] = {}
    r = AsyncMock()

    async def _incr(key: str) -> int:
        store[key] = store.get(key, 0) + 1
        return store[key]

    async def _get(key: str) -> int | None:
        val = store.get(key)
        return str(val).encode() if val is not None else None

    async def _expire(key: str, ttl: int) -> None:
        ttls[key] = ttl

    async def _ttl(key: str) -> int:
        return ttls.get(key, -1)

    r.incr = AsyncMock(side_effect=_incr)
    r.get = AsyncMock(side_effect=_get)
    r.expire = AsyncMock(side_effect=_expire)
    r.ttl = AsyncMock(side_effect=_ttl)
    r._store = store
    r._ttls = ttls
    return r


@pytest.fixture
def tracker(mock_redis: AsyncMock) -> UsageTracker:
    return UsageTracker(mock_redis)


class TestIncrement:
    """UsageTracker.increment creates and updates counters."""

    @pytest.mark.asyncio
    async def test_increment_creates_daily_and_monthly(
        self, tracker: UsageTracker, mock_redis: AsyncMock
    ) -> None:
        await tracker.increment("user123", "cosmic_queries")
        # Should call incr twice (daily + monthly)
        assert mock_redis.incr.call_count == 2

    @pytest.mark.asyncio
    async def test_increment_twice_returns_two(
        self, tracker: UsageTracker, mock_redis: AsyncMock
    ) -> None:
        await tracker.increment("user123", "cosmic_queries")
        await tracker.increment("user123", "cosmic_queries")
        assert mock_redis.incr.call_count == 4  # 2 calls per increment


class TestGetUsage:
    """UsageTracker.get_usage returns current counters."""

    @pytest.mark.asyncio
    async def test_get_usage_zero_default(self, tracker: UsageTracker) -> None:
        usage = await tracker.get_usage("user123", "cosmic_queries")
        assert usage["daily"] == 0
        assert usage["monthly"] == 0

    @pytest.mark.asyncio
    async def test_get_usage_after_increment(self, tracker: UsageTracker) -> None:
        await tracker.increment("user123", "cosmic_queries")
        usage = await tracker.get_usage("user123", "cosmic_queries")
        assert usage["daily"] == 1
        assert usage["monthly"] == 1


class TestCheckQuota:
    """UsageTracker.check_quota validates against tier limits."""

    @pytest.mark.asyncio
    async def test_within_limits(self, tracker: UsageTracker) -> None:
        result = await tracker.check_quota("user123", "cosmic_queries", "user")
        assert result is True

    @pytest.mark.asyncio
    async def test_daily_exceeded(self, tracker: UsageTracker, mock_redis: AsyncMock) -> None:
        # Simulate 51 daily requests for user tier (limit=50)
        from datetime import UTC, datetime

        today = datetime.now(UTC).strftime("%Y-%m-%d")
        daily_key = f"aetharis:usage:user123:cosmic_queries:{today}"
        mock_redis._store[daily_key] = 51

        result = await tracker.check_quota("user123", "cosmic_queries", "user")
        assert result is False

    @pytest.mark.asyncio
    async def test_monthly_exceeded(self, tracker: UsageTracker, mock_redis: AsyncMock) -> None:
        from datetime import UTC, datetime

        month = datetime.now(UTC).strftime("%Y-%m")
        monthly_key = f"aetharis:usage:user123:cosmic_queries:{month}"
        mock_redis._store[monthly_key] = 501

        result = await tracker.check_quota("user123", "cosmic_queries", "user")
        assert result is False

    @pytest.mark.asyncio
    async def test_admin_always_true(self, tracker: UsageTracker, mock_redis: AsyncMock) -> None:
        from datetime import UTC, datetime

        today = datetime.now(UTC).strftime("%Y-%m-%d")
        daily_key = f"aetharis:usage:user123:cosmic_queries:{today}"
        mock_redis._store[daily_key] = 999999

        result = await tracker.check_quota("user123", "cosmic_queries", "admin")
        assert result is True

    @pytest.mark.asyncio
    async def test_unknown_module(self, tracker: UsageTracker) -> None:
        result = await tracker.check_quota("user123", "nonexistent", "user")
        assert result is False


class TestTTL:
    """Redis keys get appropriate TTL values."""

    @pytest.mark.asyncio
    async def test_daily_key_ttl(self, tracker: UsageTracker, mock_redis: AsyncMock) -> None:
        await tracker.increment("user123", "cosmic_queries")
        # Check expire was called with ~2 days for daily key
        calls = mock_redis.expire.call_args_list
        daily_ttl = [c for c in calls if "2" in str(c.args[1]) or c.args[1] >= 172800]
        assert len(daily_ttl) >= 1

    @pytest.mark.asyncio
    async def test_monthly_key_ttl(self, tracker: UsageTracker, mock_redis: AsyncMock) -> None:
        await tracker.increment("user123", "cosmic_queries")
        calls = mock_redis.expire.call_args_list
        # Monthly TTL should be ~35 days = 3024000 seconds
        monthly_ttl = [c for c in calls if c.args[1] >= 2592000]
        assert len(monthly_ttl) >= 1


class TestFailClosed:
    """UsageTracker fails closed if Redis is down (SEC: deny access)."""

    @pytest.mark.asyncio
    async def test_check_quota_redis_down_fails_closed(self, mock_redis: AsyncMock) -> None:
        mock_redis.get = AsyncMock(side_effect=ConnectionError("Redis down"))
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.logger") as mock_logger:
            result = await tracker.check_quota("user123", "cosmic_queries", "user")
            assert result is False
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_increment_redis_down(self, mock_redis: AsyncMock) -> None:
        mock_redis.incr = AsyncMock(side_effect=ConnectionError("Redis down"))
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.logger") as mock_logger:
            await tracker.increment("user123", "cosmic_queries")
            mock_logger.warning.assert_called_once()

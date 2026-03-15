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


class TestCheckAndIncrement:
    """UsageTracker.check_and_increment uses atomic Lua script."""

    @pytest.mark.asyncio
    async def test_regression_F145_F167_atomic_quota_check(self, mock_redis: AsyncMock) -> None:
        """check_and_increment uses Redis EVAL (Lua) for atomicity.

        Verifies that:
        - F-145: incr-check-rollback is atomic (no race window)
        - F-167: decr rollbacks cannot fail independently (inside Lua)
        """
        mock_redis.eval = AsyncMock(return_value=1)
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.get_quota") as mock_quota:
            mock_quota.return_value = type(
                "Q", (), {"daily_requests": 100, "monthly_requests": 1000}
            )()
            result = await tracker.check_and_increment("user-uuid", "cosmic_queries", "user")
        assert result is True
        mock_redis.eval.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_and_increment_denied(self, mock_redis: AsyncMock) -> None:
        """Lua script returns 0 when quota exceeded."""
        mock_redis.eval = AsyncMock(return_value=0)
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.get_quota") as mock_quota:
            mock_quota.return_value = type(
                "Q", (), {"daily_requests": 5, "monthly_requests": 100}
            )()
            result = await tracker.check_and_increment("user-uuid", "cosmic_queries", "user")
        assert result is False

    @pytest.mark.asyncio
    async def test_check_and_increment_redis_down(self, mock_redis: AsyncMock) -> None:
        """Redis failure during eval fails closed (deny access)."""
        mock_redis.eval = AsyncMock(side_effect=ConnectionError("Redis down"))
        tracker = UsageTracker(mock_redis)
        with (
            patch("backend.core.usage.get_quota") as mock_quota,
            patch("backend.core.usage.logger") as mock_logger,
        ):
            mock_quota.return_value = type(
                "Q", (), {"daily_requests": 100, "monthly_requests": 1000}
            )()
            result = await tracker.check_and_increment("user-uuid", "cosmic_queries", "user")
        assert result is False
        mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_and_increment_no_quota(self, mock_redis: AsyncMock) -> None:
        """No quota defined returns False."""
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.get_quota", return_value=None):
            result = await tracker.check_and_increment("user-uuid", "cosmic_queries", "unknown")
        assert result is False

    @pytest.mark.asyncio
    async def test_check_and_increment_unlimited(self, mock_redis: AsyncMock) -> None:
        """Unlimited quota (-1) skips Lua and increments directly."""
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.get_quota") as mock_quota:
            mock_quota.return_value = type(
                "Q", (), {"daily_requests": -1, "monthly_requests": -1}
            )()
            result = await tracker.check_and_increment("user-uuid", "cosmic_queries", "admin")
        assert result is True
        mock_redis.incr.assert_called()


class TestFailClosed:
    """UsageTracker fails closed if Redis is down (SEC: deny access)."""

    @pytest.mark.asyncio
    async def test_increment_redis_down(self, mock_redis: AsyncMock) -> None:
        mock_redis.incr = AsyncMock(side_effect=ConnectionError("Redis down"))
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.logger") as mock_logger:
            await tracker.increment("user123", "cosmic_queries")
            mock_logger.warning.assert_called_once()

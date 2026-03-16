"""Tests for backend.core.usage -- TDD: written before implementation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.usage import UsageTracker


@pytest.fixture
def mock_redis() -> AsyncMock:
    """Fake Redis client that stores values in a dict.

    Supports both direct calls (get_usage) and pipeline context (increment).
    """
    store: dict[str, int] = {}
    ttls: dict[str, int] = {}

    def _make_incr(target_store: dict[str, int]):
        def _incr(key: str) -> int:
            target_store[key] = target_store.get(key, 0) + 1
            return target_store[key]

        return _incr

    def _make_expire(target_ttls: dict[str, int]):
        def _expire(key: str, ttl: int) -> bool:
            target_ttls[key] = ttl
            return True

        return _expire

    r = AsyncMock()
    r.incr = AsyncMock(side_effect=_make_incr(store))
    r.get = AsyncMock(side_effect=lambda key: str(store[key]).encode() if key in store else None)
    r.expire = AsyncMock(side_effect=_make_expire(ttls))
    r.ttl = AsyncMock(side_effect=lambda key: ttls.get(key, -1))

    # Pipeline mock: buffers commands and executes them on execute()
    pipe_mock = MagicMock()
    pipe_mock.incr = MagicMock(side_effect=_make_incr(store))
    pipe_mock.expire = MagicMock(side_effect=_make_expire(ttls))
    pipe_mock.execute = AsyncMock(return_value=[])
    pipe_mock.__aenter__ = AsyncMock(return_value=pipe_mock)
    pipe_mock.__aexit__ = AsyncMock(return_value=False)
    r.pipeline = MagicMock(return_value=pipe_mock)
    r._pipe_mock = pipe_mock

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
        pipe = mock_redis._pipe_mock
        assert pipe.incr.call_count == 2

    @pytest.mark.asyncio
    async def test_increment_twice_returns_two(
        self, tracker: UsageTracker, mock_redis: AsyncMock
    ) -> None:
        await tracker.increment("user123", "cosmic_queries")
        await tracker.increment("user123", "cosmic_queries")
        pipe = mock_redis._pipe_mock
        assert pipe.incr.call_count == 4  # 2 calls per increment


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
        pipe = mock_redis._pipe_mock
        calls = pipe.expire.call_args_list
        daily_ttl = [c for c in calls if c.args[1] >= 172800]
        assert len(daily_ttl) >= 1

    @pytest.mark.asyncio
    async def test_monthly_key_ttl(self, tracker: UsageTracker, mock_redis: AsyncMock) -> None:
        await tracker.increment("user123", "cosmic_queries")
        pipe = mock_redis._pipe_mock
        calls = pipe.expire.call_args_list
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
        """Unlimited quota (-1) skips Lua and increments via pipeline."""
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.get_quota") as mock_quota:
            mock_quota.return_value = type(
                "Q", (), {"daily_requests": -1, "monthly_requests": -1}
            )()
            result = await tracker.check_and_increment("user-uuid", "cosmic_queries", "admin")
        assert result is True
        mock_redis.pipeline.assert_called()


class TestIncrementAtomicity:
    """F-263: increment() must use a Redis pipeline (atomic INCR+EXPIRE)."""

    @pytest.mark.asyncio
    async def test_regression_F263_increment_uses_pipeline(self, mock_redis: AsyncMock) -> None:
        """increment() must send all commands in a single pipeline (MULTI/EXEC),
        not as separate awaits that can be interrupted by a connection drop."""
        tracker = UsageTracker(mock_redis)
        await tracker.increment("user123", "cosmic_queries")

        mock_redis.pipeline.assert_called_once_with(transaction=True)
        pipe = mock_redis._pipe_mock
        assert pipe.incr.call_count == 2
        assert pipe.expire.call_count == 2
        pipe.execute.assert_awaited_once()


class TestFailClosed:
    """UsageTracker fails closed if Redis is down (SEC: deny access)."""

    @pytest.mark.asyncio
    async def test_increment_redis_down(self, mock_redis: AsyncMock) -> None:
        mock_redis.pipeline = MagicMock(side_effect=ConnectionError("Redis down"))
        tracker = UsageTracker(mock_redis)
        with patch("backend.core.usage.logger") as mock_logger:
            await tracker.increment("user123", "cosmic_queries")
            mock_logger.warning.assert_called_once()

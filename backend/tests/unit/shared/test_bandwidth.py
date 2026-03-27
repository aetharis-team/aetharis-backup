"""Tests for backend.shared.data_sources.bandwidth -- BandwidthTracker."""

from __future__ import annotations

import logging

import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.data_sources.bandwidth import _KEY_PREFIX, _TTL_SECONDS, BandwidthTracker

pytestmark = pytest.mark.unit


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def tracker(fake_redis: FakeRedis) -> BandwidthTracker:
    return BandwidthTracker(redis=fake_redis, warn_mb=80, error_mb=95)


# -- record_bytes -------------------------------------------------------------


class TestRecordBytes:
    async def test_single_record(self, tracker: BandwidthTracker, fake_redis: FakeRedis) -> None:
        await tracker.record_bytes(1024)
        key = tracker._today_key()
        raw = await fake_redis.get(key)
        assert int(raw) == 1024

    async def test_accumulates(self, tracker: BandwidthTracker, fake_redis: FakeRedis) -> None:
        await tracker.record_bytes(1000)
        await tracker.record_bytes(2000)
        key = tracker._today_key()
        raw = await fake_redis.get(key)
        assert int(raw) == 3000

    async def test_sets_ttl(self, tracker: BandwidthTracker, fake_redis: FakeRedis) -> None:
        await tracker.record_bytes(100)
        key = tracker._today_key()
        ttl = await fake_redis.ttl(key)
        assert ttl > 0
        assert ttl <= _TTL_SECONDS

    async def test_zero_bytes_ignored(
        self, tracker: BandwidthTracker, fake_redis: FakeRedis
    ) -> None:
        await tracker.record_bytes(0)
        key = tracker._today_key()
        raw = await fake_redis.get(key)
        assert raw is None

    async def test_negative_bytes_ignored(
        self, tracker: BandwidthTracker, fake_redis: FakeRedis
    ) -> None:
        await tracker.record_bytes(-100)
        key = tracker._today_key()
        raw = await fake_redis.get(key)
        assert raw is None


# -- get_today_mb --------------------------------------------------------------


class TestGetTodayMb:
    async def test_no_data_returns_zero(self, tracker: BandwidthTracker) -> None:
        mb = await tracker.get_today_mb()
        assert mb == 0.0

    async def test_conversion(self, tracker: BandwidthTracker) -> None:
        one_mb = 1024 * 1024
        await tracker.record_bytes(one_mb)
        mb = await tracker.get_today_mb()
        assert mb == pytest.approx(1.0)

    async def test_partial_mb(self, tracker: BandwidthTracker) -> None:
        half_mb = 1024 * 512
        await tracker.record_bytes(half_mb)
        mb = await tracker.get_today_mb()
        assert mb == pytest.approx(0.5)


# -- check_thresholds ---------------------------------------------------------


class TestCheckThresholds:
    async def test_ok(self, tracker: BandwidthTracker) -> None:
        await tracker.record_bytes(10 * 1024 * 1024)  # 10 MB
        mb, level = await tracker.check_thresholds()
        assert level == "ok"
        assert mb == pytest.approx(10.0)

    async def test_warning(
        self, tracker: BandwidthTracker, caplog: pytest.LogCaptureFixture
    ) -> None:
        await tracker.record_bytes(85 * 1024 * 1024)  # 85 MB
        with caplog.at_level(logging.WARNING):
            mb, level = await tracker.check_thresholds()
        assert level == "warning"
        assert mb == pytest.approx(85.0)
        assert any("WARNING" in r.message for r in caplog.records)

    async def test_error(self, tracker: BandwidthTracker, caplog: pytest.LogCaptureFixture) -> None:
        await tracker.record_bytes(96 * 1024 * 1024)  # 96 MB
        with caplog.at_level(logging.ERROR):
            mb, level = await tracker.check_thresholds()
        assert level == "error"
        assert mb == pytest.approx(96.0)
        assert any("ERROR" in r.message for r in caplog.records)

    async def test_exactly_at_warn_threshold(self, tracker: BandwidthTracker) -> None:
        await tracker.record_bytes(80 * 1024 * 1024)
        _, level = await tracker.check_thresholds()
        assert level == "warning"

    async def test_exactly_at_error_threshold(self, tracker: BandwidthTracker) -> None:
        await tracker.record_bytes(95 * 1024 * 1024)
        _, level = await tracker.check_thresholds()
        assert level == "error"

    async def test_no_data(self, tracker: BandwidthTracker) -> None:
        mb, level = await tracker.check_thresholds()
        assert level == "ok"
        assert mb == 0.0

    async def test_custom_thresholds(self, fake_redis: FakeRedis) -> None:
        custom = BandwidthTracker(redis=fake_redis, warn_mb=10, error_mb=20)
        await custom.record_bytes(15 * 1024 * 1024)
        _, level = await custom.check_thresholds()
        assert level == "warning"

        await custom.record_bytes(10 * 1024 * 1024)  # total 25 MB
        _, level = await custom.check_thresholds()
        assert level == "error"


# -- Key format ---------------------------------------------------------------


class TestKeyFormat:
    def test_key_prefix(self, tracker: BandwidthTracker) -> None:
        key = tracker._today_key()
        assert key.startswith(_KEY_PREFIX)

    def test_key_contains_date(self, tracker: BandwidthTracker) -> None:
        key = tracker._today_key()
        # Key format: aetharis:bandwidth:celestrak:YYYY-MM-DD
        parts = key.split(":")
        assert len(parts) == 4
        date_part = parts[3]
        assert len(date_part) == 10  # YYYY-MM-DD


# -- TTL constant --------------------------------------------------------------


class TestRedisDown:
    """Verify best-effort behavior when Redis is unavailable."""

    async def test_record_bytes_survives_redis_error(self, fake_redis: FakeRedis) -> None:
        tracker = BandwidthTracker(redis=fake_redis)
        await fake_redis.aclose()
        # Should not raise -- best-effort
        await tracker.record_bytes(1024)

    async def test_get_today_mb_returns_zero_on_redis_error(self, fake_redis: FakeRedis) -> None:
        tracker = BandwidthTracker(redis=fake_redis)
        await fake_redis.aclose()
        mb = await tracker.get_today_mb()
        assert mb == 0.0

    async def test_check_thresholds_returns_ok_on_redis_error(self, fake_redis: FakeRedis) -> None:
        tracker = BandwidthTracker(redis=fake_redis)
        await fake_redis.aclose()
        mb, level = await tracker.check_thresholds()
        assert level == "ok"
        assert mb == 0.0


class TestConstants:
    def test_ttl_is_48h(self) -> None:
        assert _TTL_SECONDS == 172800

"""Tests for Celestrak satellite data source (backend.shared.data_sources.celestrak)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pandas as pd
import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.data_sources.celestrak import (
    _MAX_RETRIES,
    _OMM_REQUIRED_FIELDS,
    HEALTH_CACHE_SOURCE,
    HEALTH_CACHE_TTL,
    HEALTH_CACHE_TTL_BANNED,
    CelestrakFetchError,
    Satellite,
    _parse_gp_json,
    _reconstruct_satellites,
    _record_success,
    _request_with_retry,
    fetch_all_categories,
    fetch_celestrak,
    fetch_iss,
    get_satellite_by_norad,
    get_satellite_categories,
    satellites_to_dataframe,
)

pytestmark = pytest.mark.unit

# OMM fields matching ISS orbital parameters
_ISS_OMM: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-02-14T13:10:30",
    "MEAN_MOTION": 15.4958164,
    "ECCENTRICITY": 0.0002026,
    "INCLINATION": 51.64,
    "RA_OF_ASC_NODE": 208.9163,
    "ARG_OF_PERICENTER": 358.0832,
    "MEAN_ANOMALY": 54.2643,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
    "OBJECT_TYPE": "PAYLOAD",
    "COUNTRY_CODE": "US",
}


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="aetharis")


def _make_gp_entry(
    norad_id: int = 25544,
    name: str = "ISS (ZARYA)",
    epoch: str = "2024-02-14T13:10:30",
    **overrides: Any,
) -> dict[str, Any]:
    entry = dict(_ISS_OMM)
    entry["NORAD_CAT_ID"] = norad_id
    entry["OBJECT_NAME"] = name
    entry["EPOCH"] = epoch
    entry.update(overrides)
    return entry


def _make_sat(name: str = "ISS", norad_id: int = 25544) -> Satellite:
    return Satellite(
        name=name,
        norad_id=norad_id,
        intl_designator="1998-067A",
        omm=dict(_ISS_OMM),
        epoch=datetime(2024, 2, 14),
    )


# -- Satellite dataclass ------------------------------------------------------


class TestSatellite:
    def test_to_dict(self):
        sat = _make_sat()
        d = sat.to_dict()
        assert d["name"] == "ISS"
        assert d["norad_id"] == 25544
        assert d["epoch"] == "2024-02-14T00:00:00"
        assert "omm" in d
        assert d["omm"]["MEAN_MOTION"] == 15.4958164

    def test_to_dict_exposes_object_type_from_omm(self):
        """GH-473: to_dict() must expose object_type at top level from omm OBJECT_TYPE."""
        sat = _make_sat()
        d = sat.to_dict()
        assert d["object_type"] == "PAYLOAD"

    def test_to_dict_object_type_none_when_omm_missing_key(self):
        """GH-473: object_type is None when omm has no OBJECT_TYPE."""
        omm = dict(_ISS_OMM)
        del omm["OBJECT_TYPE"]
        sat = Satellite(
            name="UNKNOWN",
            norad_id=99999,
            intl_designator="",
            omm=omm,
            epoch=None,
        )
        d = sat.to_dict()
        assert d["object_type"] is None

    def test_epoch_none_handling(self):
        sat = Satellite(
            name="X",
            norad_id=1,
            intl_designator="",
            omm=dict(_ISS_OMM),
            epoch=None,
        )
        assert sat.to_dict()["epoch"] is None


# -- fetch_celestrak ----------------------------------------------------------


class TestFetchCelestrak:
    async def test_cache_hit(self, cache):
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)

        result = await fetch_celestrak(cache, "stations")
        assert len(result) == 1
        assert result[0].norad_id == 25544

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_cache_miss_fetches(self, mock_req, cache):
        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_ctx = AsyncMock()
            mock_client_cls.return_value.__aenter__ = mock_ctx
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = MagicMock()

            result = await fetch_celestrak(cache, "stations")

        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"
        cached = await cache.get("celestrak", "stations")
        assert cached is not None

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_stale_fallback(self, mock_req, cache):
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        mock_req.side_effect = httpx.ConnectError("offline")

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await fetch_celestrak(cache, "stations")

        assert len(result) == 1
        assert result[0].name == "ISS"

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_force_refresh(self, mock_req, cache):
        old_data = [
            Satellite(
                name="OLD",
                norad_id=1,
                intl_designator="",
                omm=dict(_ISS_OMM),
            ).to_dict()
        ]
        await cache.set("celestrak", "stations", old_data, ttl=3600)

        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_uses_format_json(self, mock_req, cache):
        """Verify fetch_celestrak requests FORMAT=json from Celestrak."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            await fetch_celestrak(cache, "stations")

        call_args = mock_req.call_args
        url = call_args[0][1] if len(call_args[0]) > 1 else call_args[1].get("url", "")
        assert "FORMAT=json" in url
        assert "FORMAT=tle" not in url

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_raises_when_no_stale_cache(self, mock_req, cache):
        """#160: ConnectError without stale cache must raise CelestrakFetchError."""
        mock_req.side_effect = httpx.ConnectError("offline")

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            with pytest.raises(CelestrakFetchError, match="no stale cache"):
                await fetch_celestrak(cache, "stations")

    async def test_unknown_category(self, cache):
        result = await fetch_celestrak(cache, "nonexistent_category_xyz")
        assert result == []

    async def test_limit(self, cache):
        sat_data = [
            Satellite(
                name=f"SAT{i}",
                norad_id=i,
                intl_designator="",
                omm=dict(_ISS_OMM),
            ).to_dict()
            for i in range(1, 11)
        ]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)
        result = await fetch_celestrak(cache, "stations", limit=3)
        assert len(result) == 3


# -- fetch_iss ----------------------------------------------------------------


class TestFetchIss:
    async def test_found(self, cache):
        sat_data = [
            _make_sat(name="ISS (ZARYA)", norad_id=25544).to_dict(),
            Satellite(
                name="TIANGONG",
                norad_id=48274,
                intl_designator="",
                omm=dict(_ISS_OMM),
            ).to_dict(),
        ]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)

        result = await fetch_iss(cache)
        assert result is not None
        assert result.norad_id == 25544

    async def test_empty(self, cache):
        await cache.set("celestrak", "stations", [], ttl=3600)
        result = await fetch_iss(cache)
        assert result is None

    @patch("backend.shared.data_sources.celestrak.fetch_celestrak")
    async def test_fetch_iss_returns_none_on_fetch_error(self, mock_fetch, cache):
        """#160: CelestrakFetchError in fetch_celestrak -> fetch_iss returns None."""
        mock_fetch.side_effect = CelestrakFetchError("offline")
        result = await fetch_iss(cache)
        assert result is None


# -- fetch_all_categories -----------------------------------------------------


class TestFetchAllCategories:
    async def test_regression_F361_failed_category_logs_warning(self, cache, caplog):
        """F-361: fetch errors per category must log at WARNING, not DEBUG."""
        import logging

        await cache.set(
            "celestrak",
            "stations",
            [_make_sat().to_dict()],
            ttl=3600,
        )

        async def _mock_fetch(cache, cat, *, limit=200):
            if cat == "weather":
                raise ConnectionError("offline")
            return await fetch_celestrak(cache, cat, limit=limit)

        with (
            patch(
                "backend.shared.data_sources.celestrak.fetch_celestrak",
                side_effect=_mock_fetch,
            ),
            caplog.at_level(logging.WARNING, logger="backend.shared.data_sources.celestrak"),
        ):
            result = await fetch_all_categories(cache, categories=["stations", "weather"])

        assert len(result) == 1
        warning_msgs = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert any("weather" in r.message for r in warning_msgs), (
            "Failed category fetch should log at WARNING level, not DEBUG"
        )

    async def test_multiple_categories(self, cache):
        await cache.set(
            "celestrak",
            "stations",
            [_make_sat(name="ISS", norad_id=25544).to_dict()],
            ttl=3600,
        )
        await cache.set(
            "celestrak",
            "weather",
            [_make_sat(name="NOAA 15", norad_id=25338).to_dict()],
            ttl=3600,
        )

        result = await fetch_all_categories(cache, categories=["stations", "weather"])
        assert len(result) == 2

    async def test_dedup_by_norad(self, cache):
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)
        await cache.set("celestrak", "active", sat_data, ttl=3600)

        result = await fetch_all_categories(cache, categories=["stations", "active"])
        assert len(result) == 1


# -- Utilities ----------------------------------------------------------------


class TestUtilities:
    def test_categories_dict(self):
        cats = get_satellite_categories()
        assert "stations" in cats
        assert "starlink" in cats

    def test_norad_lookup(self):
        sats = [
            _make_sat(name="ISS", norad_id=25544),
            _make_sat(name="OTHER", norad_id=99999),
        ]
        found = get_satellite_by_norad(25544, sats)
        assert found is not None
        assert found.name == "ISS"
        assert get_satellite_by_norad(11111, sats) is None

    def test_to_dataframe(self):
        sats = [_make_sat()]
        df = satellites_to_dataframe(sats)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 1
        assert "norad_id" in df.columns

        empty_df = satellites_to_dataframe([])
        assert empty_df.empty


# -- _parse_gp_json / _reconstruct_satellites ---------------------------------


class TestParseGpJson:
    def test_valid_entry(self):
        result = _parse_gp_json([_make_gp_entry()])
        assert len(result) == 1
        assert result[0].norad_id == 25544
        assert result[0].omm["MEAN_MOTION"] == 15.4958164

    def test_missing_omm_field_skipped(self):
        entry = _make_gp_entry()
        del entry["MEAN_MOTION"]
        assert _parse_gp_json([entry]) == []

    def test_invalid_norad_skipped(self):
        entry = _make_gp_entry()
        entry["NORAD_CAT_ID"] = None
        assert _parse_gp_json([entry]) == []

    def test_zero_norad_skipped(self):
        entry = _make_gp_entry(norad_id=0)
        assert _parse_gp_json([entry]) == []

    def test_required_fields_constant(self):
        """All required OMM fields are declared."""
        assert "MEAN_MOTION" in _OMM_REQUIRED_FIELDS
        assert "ECCENTRICITY" in _OMM_REQUIRED_FIELDS
        assert "NORAD_CAT_ID" in _OMM_REQUIRED_FIELDS
        assert len(_OMM_REQUIRED_FIELDS) == 16


class TestReconstructSatellites:
    def test_valid(self):
        data = [_make_sat().to_dict()]
        result = _reconstruct_satellites(data)
        assert len(result) == 1
        assert result[0].epoch is not None
        assert result[0].omm["MEAN_MOTION"] == 15.4958164

    def test_empty_and_none(self):
        assert _reconstruct_satellites(None) == []
        assert _reconstruct_satellites([]) == []

    def test_old_format_without_omm_skipped(self):
        """Cache entries from old TLE format (no 'omm' key) are gracefully skipped."""
        old_data = [
            {
                "name": "ISS",
                "norad_id": 25544,
                "intl_designator": "",
                "tle_line1": "...",
                "tle_line2": "...",
                "epoch": "2024-02-14T00:00:00",
            }
        ]
        result = _reconstruct_satellites(old_data)
        assert result == []


# -- Circuit breaker (GH-254-275) --------------------------------------------


class TestCircuitBreaker:
    """Circuit breaker skips HTTP when Celestrak is known-unhealthy."""

    async def _set_health_unhealthy(self, cache: RedisCache) -> None:
        """Write an unhealthy health status into cache (mimics DataSourceHealthChecker)."""
        await cache.set(
            HEALTH_CACHE_SOURCE,
            "celestrak",
            {
                "source": "celestrak",
                "healthy": False,
                "latency_ms": 10000.0,
                "last_checked": "2024-02-14T00:00:00+00:00",
                "error": "timeout",
            },
            ttl=300,
        )

    async def _set_health_healthy(self, cache: RedisCache) -> None:
        """Write a healthy health status into cache."""
        await cache.set(
            HEALTH_CACHE_SOURCE,
            "celestrak",
            {
                "source": "celestrak",
                "healthy": True,
                "latency_ms": 50.0,
                "last_checked": "2024-02-14T00:00:00+00:00",
                "error": None,
            },
            ttl=300,
        )

    async def test_circuit_breaker_returns_stale_cache(self, cache):
        """When Celestrak is unhealthy and stale cache exists, return stale data."""
        # Put stale satellite data in cache
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        # Expire it manually
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        await self._set_health_unhealthy(cache)

        # No HTTP mock needed -- circuit breaker should prevent any HTTP call
        result = await fetch_celestrak(cache, "stations", force_refresh=True)
        assert len(result) == 1
        assert result[0].norad_id == 25544

    async def test_circuit_breaker_raises_without_stale(self, cache):
        """When Celestrak is unhealthy and no stale cache, raise CelestrakFetchError."""
        await self._set_health_unhealthy(cache)

        with pytest.raises(CelestrakFetchError, match="circuit breaker open"):
            await fetch_celestrak(cache, "stations", force_refresh=True)

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_circuit_breaker_allows_when_healthy(self, mock_req, cache):
        """When Celestrak is healthy, proceed with normal HTTP fetch."""
        await self._set_health_healthy(cache)

        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result) == 1
        mock_req.assert_called_once()

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_circuit_breaker_allows_when_no_health_data(self, mock_req, cache):
        """When no health data is cached, proceed with normal HTTP fetch."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result) == 1
        mock_req.assert_called_once()

    async def test_circuit_breaker_skips_http_on_cache_hit(self, cache):
        """When fresh cache exists, circuit breaker is never reached (no force_refresh)."""
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)
        await self._set_health_unhealthy(cache)

        # Should return cached data without hitting circuit breaker
        result = await fetch_celestrak(cache, "stations")
        assert len(result) == 1

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_successful_fetch_resets_circuit_breaker(self, mock_req, cache):
        """GH-514: Successful fetch must reset health cache to healthy=True."""
        await self._set_health_unhealthy(cache)

        # Verify circuit breaker is open
        health_before = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
        assert health_before is not None
        assert health_before["healthy"] is False

        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            # force_refresh bypasses fresh cache check, but circuit breaker
            # check sees healthy=False and would normally short-circuit.
            # However, if no stale data exists for the category, it raises.
            # So we need the circuit breaker to NOT be open for this to work.
            # Instead, test with a category that bypasses the breaker
            # (breaker only blocks when healthy is False AND stale is available
            # OR raises if no stale). We first clear the health cache so the
            # fetch proceeds, then verify _record_success was called.
            await cache.delete(HEALTH_CACHE_SOURCE, "celestrak")
            result = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result) == 1
        # After success, health cache must be set to healthy=True
        health_after = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
        assert health_after is not None
        assert health_after["healthy"] is True
        assert health_after["source"] == "celestrak"
        assert health_after["error"] is None

    async def test_record_success_writes_healthy_status(self, cache):
        """GH-514: _record_success() must write healthy=True to health:celestrak."""
        # Set unhealthy first
        await self._set_health_unhealthy(cache)
        health = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
        assert health["healthy"] is False

        # Call _record_success
        await _record_success(cache)

        # Verify health is now healthy
        health = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
        assert health is not None
        assert health["healthy"] is True
        assert health["source"] == "celestrak"
        assert health["error"] is None
        assert health["last_checked"] is not None

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_circuit_breaker_closes_after_recovery(self, mock_req, cache):
        """GH-514: After Celestrak recovers, next fetch closes the circuit breaker.

        Scenario: Celestrak was down (unhealthy), then recovers. The first
        successful fetch must reset the breaker so subsequent fetches don't
        need to wait for TTL expiry.
        """
        # 1. Mark unhealthy and put stale data
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))
        await self._set_health_unhealthy(cache)

        # 2. First fetch hits circuit breaker -> returns stale
        result_stale = await fetch_celestrak(cache, "stations", force_refresh=True)
        assert len(result_stale) == 1

        # 3. Simulate recovery: clear health cache (TTL expired or manual)
        await cache.delete(HEALTH_CACHE_SOURCE, "celestrak")

        # 4. Next fetch succeeds -> should call _record_success
        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            result_fresh = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result_fresh) == 1
        assert result_fresh[0].name == "ISS (ZARYA)"

        # 5. Health cache is now healthy
        health = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
        assert health is not None
        assert health["healthy"] is True


# -- Constants (GH-254-275) --------------------------------------------------


class TestReducedTimeoutAndRetries:
    def test_max_retries_aligned_with_spacetrack(self):
        """_MAX_RETRIES should be 2 (total 3 attempts), aligned with SpaceTrack (GH-515)."""
        assert _MAX_RETRIES == 2

    def test_request_with_retry_no_hardcoded_timeout(self):
        """_request_with_retry should not accept a timeout parameter (GH-515).

        Timeout is now configured on the AsyncClient via httpx.Timeout,
        using settings.external_api_timeout instead of a hardcoded 10s.
        """
        import inspect

        sig = inspect.signature(_request_with_retry)
        assert "timeout" not in sig.parameters


# -- Bandwidth hard-stop (GH-530-A) -------------------------------------------


class TestBandwidthHardStop:
    """(A) fetch_celestrak must block HTTP when daily bandwidth exceeds the error threshold."""

    async def test_blocks_when_bandwidth_exceeded(self, cache: RedisCache) -> None:
        """When bandwidth >= error_mb, return stale cache instead of fetching."""
        # Put stale data
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        # Simulate bandwidth over error threshold (95 MB = 99614720 bytes)
        bw_key = f"aetharis:bandwidth:celestrak:{datetime.now().strftime('%Y-%m-%d')}"
        await cache._redis.set(bw_key, str(100 * 1024 * 1024))  # 100 MB

        result = await fetch_celestrak(cache, "stations", force_refresh=True)
        assert len(result) == 1
        assert result[0].norad_id == 25544

    async def test_raises_when_exceeded_and_no_stale(self, cache: RedisCache) -> None:
        """When bandwidth exceeded and no stale cache, raise CelestrakFetchError."""
        bw_key = f"aetharis:bandwidth:celestrak:{datetime.now().strftime('%Y-%m-%d')}"
        await cache._redis.set(bw_key, str(100 * 1024 * 1024))

        with pytest.raises(CelestrakFetchError, match="Bandwidth limit"):
            await fetch_celestrak(cache, "stations", force_refresh=True)

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_allows_when_below_threshold(self, mock_req, cache: RedisCache) -> None:
        """When bandwidth < error_mb, proceed with normal fetch."""
        bw_key = f"aetharis:bandwidth:celestrak:{datetime.now().strftime('%Y-%m-%d')}"
        await cache._redis.set(bw_key, str(50 * 1024 * 1024))  # 50 MB < 95 MB

        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_resp.content = b"x" * 1000
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls:
            mock_cls.return_value.__aenter__ = AsyncMock()
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            result = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result) == 1
        mock_req.assert_called_once()


# -- Request cooldown (GH-530-B) ----------------------------------------------


class TestRequestCooldown:
    """(B) fetch_celestrak must respect a per-category cooldown between HTTP requests."""

    async def test_cooldown_serves_stale_cache(self, cache: RedisCache) -> None:
        """When cooldown is active, serve stale data without HTTP request."""
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        # Set cooldown key
        await cache._redis.setex("aetharis:celestrak:cooldown:stations", 7200, "1")

        result = await fetch_celestrak(cache, "stations", force_refresh=True)
        assert len(result) == 1
        assert result[0].norad_id == 25544

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_cooldown_safety_valve_when_no_stale(self, mock_req, cache: RedisCache) -> None:
        """When cooldown active but no stale cache, allow fetch as safety valve."""
        await cache._redis.setex("aetharis:celestrak:cooldown:stations", 7200, "1")

        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_resp.content = b"x" * 1000
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls:
            mock_cls.return_value.__aenter__ = AsyncMock()
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            result = await fetch_celestrak(cache, "stations", force_refresh=True)

        assert len(result) == 1
        mock_req.assert_called_once()

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_successful_fetch_sets_cooldown(self, mock_req, cache: RedisCache) -> None:
        """After a successful fetch, a cooldown key must be set in Redis."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_resp.content = b"x" * 1000
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls:
            mock_cls.return_value.__aenter__ = AsyncMock()
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            await fetch_celestrak(cache, "stations", force_refresh=True)

        cooldown_val = await cache._redis.get("aetharis:celestrak:cooldown:stations")
        assert cooldown_val is not None


# -- HTTP 403 circuit breaker (GH-530-D) --------------------------------------


class TestHttp403CircuitBreaker:
    """(D) HTTP 403 from Celestrak must open the circuit breaker immediately."""

    async def test_403_opens_circuit_breaker(self, cache: RedisCache) -> None:
        """HTTP 403 must set health:celestrak to unhealthy."""
        # Put stale data so the error handler can return something
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 403
        mock_resp.text = "Banned"
        mock_resp.headers = {}
        mock_resp.request = MagicMock()

        with patch("backend.shared.data_sources.celestrak._request_with_retry") as mock_req:
            mock_req.side_effect = httpx.HTTPStatusError(
                "403 Forbidden",
                request=MagicMock(),
                response=mock_resp,
            )
            with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls:
                mock_cls.return_value.__aenter__ = AsyncMock()
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
                result = await fetch_celestrak(cache, "stations", force_refresh=True)

        # Should return stale data
        assert len(result) == 1

        # Circuit breaker should now be open
        health = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
        assert health is not None
        assert health["healthy"] is False
        assert health["error"] == "access_denied_403"

    async def test_403_raises_when_no_stale(self, cache: RedisCache) -> None:
        """HTTP 403 with no stale cache must raise CelestrakFetchError."""
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 403
        mock_resp.request = MagicMock()

        with patch("backend.shared.data_sources.celestrak._request_with_retry") as mock_req:
            mock_req.side_effect = httpx.HTTPStatusError(
                "403 Forbidden",
                request=MagicMock(),
                response=mock_resp,
            )
            with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls:
                mock_cls.return_value.__aenter__ = AsyncMock()
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
                with pytest.raises(CelestrakFetchError, match="no stale cache"):
                    await fetch_celestrak(cache, "stations", force_refresh=True)

    async def test_403_uses_banned_ttl(self, cache: RedisCache) -> None:
        """#534: HTTP 403 must use HEALTH_CACHE_TTL_BANNED (1h), not the standard 5min TTL."""
        sat_data = [_make_sat().to_dict()]
        await cache.set("celestrak", "stations", sat_data, ttl=1)
        raw_key = "aetharis:celestrak:stations"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 403
        mock_resp.request = MagicMock()

        with patch("backend.shared.data_sources.celestrak._request_with_retry") as mock_req:
            mock_req.side_effect = httpx.HTTPStatusError(
                "403 Forbidden",
                request=MagicMock(),
                response=mock_resp,
            )
            with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls:
                mock_cls.return_value.__aenter__ = AsyncMock()
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
                await fetch_celestrak(cache, "stations", force_refresh=True)

        # Read the raw Redis key to check the physical TTL
        health_key = "aetharis:health:celestrak"
        raw_health = await cache._redis.get(health_key)
        assert raw_health is not None
        # The Redis physical TTL should be 2x the logical TTL (see RedisCache.set)
        redis_ttl = await cache._redis.ttl(health_key)
        # TTL should be close to 2 * HEALTH_CACHE_TTL_BANNED (7200s), not 2 * 300 (600s)
        assert redis_ttl > HEALTH_CACHE_TTL * 2, (
            f"Redis TTL {redis_ttl}s is too short -- expected >600s "
            f"(should be ~{HEALTH_CACHE_TTL_BANNED * 2}s for banned TTL)"
        )

    def test_banned_ttl_constant_value(self) -> None:
        """#534: HEALTH_CACHE_TTL_BANNED must be 3600s (1 hour)."""
        assert HEALTH_CACHE_TTL_BANNED == 3600
        assert HEALTH_CACHE_TTL_BANNED > HEALTH_CACHE_TTL

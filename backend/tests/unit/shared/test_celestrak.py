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
    CelestrakFetchError,
    Satellite,
    _parse_gp_json,
    _reconstruct_satellites,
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


# -- Constants (GH-254-275) --------------------------------------------------


class TestReducedTimeoutAndRetries:
    def test_max_retries_reduced(self):
        """_MAX_RETRIES should be 1 (total 2 attempts)."""
        assert _MAX_RETRIES == 1

    def test_request_with_retry_default_timeout(self):
        """Default timeout in _request_with_retry should be 10s."""
        import inspect

        sig = inspect.signature(_request_with_retry)
        assert sig.parameters["timeout"].default == 10.0

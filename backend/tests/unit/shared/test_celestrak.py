"""Tests for Celestrak TLE data source (backend.shared.data_sources.celestrak)."""

from __future__ import annotations

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pandas as pd
import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.data_sources.celestrak import (
    CelestrakFetchError,
    Satellite,
    _parse_gp_json,
    _reconstruct_satellites,
    fetch_all_categories,
    fetch_iss,
    fetch_tle,
    get_satellite_by_norad,
    get_tle_categories,
    parse_tle_epoch,
    parse_tle_text,
    satellites_to_dataframe,
)

# Valid TLE lines (ISS) with correct checksums
TLE_LINE1 = "1 25544U 98067A   24045.54896991  .00016717  00000+0  10270-3 0  9103"
TLE_LINE2 = "2 25544  51.6400 208.9163 0002026 358.0832  54.2643 15.4958164      3"

TLE_TEXT = f"""ISS (ZARYA)
{TLE_LINE1}
{TLE_LINE2}
"""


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
    tle1: str = TLE_LINE1,
    tle2: str = TLE_LINE2,
    epoch: str = "2024-02-14T13:10:30",
) -> dict:
    return {
        "NORAD_CAT_ID": str(norad_id),
        "OBJECT_NAME": name,
        "OBJECT_ID": "1998-067A",
        "TLE_LINE1": tle1,
        "TLE_LINE2": tle2,
        "EPOCH": epoch,
    }


# -- Satellite dataclass ------------------------------------------------------


class TestSatellite:
    def test_to_dict(self):
        sat = Satellite(
            name="ISS",
            norad_id=25544,
            intl_designator="1998-067A",
            tle_line1=TLE_LINE1,
            tle_line2=TLE_LINE2,
            epoch=datetime(2024, 2, 14),
        )
        d = sat.to_dict()
        assert d["name"] == "ISS"
        assert d["norad_id"] == 25544
        assert d["epoch"] == "2024-02-14T00:00:00"

    def test_epoch_none_handling(self):
        sat = Satellite(
            name="X",
            norad_id=1,
            intl_designator="",
            tle_line1=TLE_LINE1,
            tle_line2=TLE_LINE2,
            epoch=None,
        )
        assert sat.to_dict()["epoch"] is None


# -- parse_tle_epoch ----------------------------------------------------------


class TestParseTleEpoch:
    def test_year_2000_plus(self):
        result = parse_tle_epoch("24045.54896991")
        assert result is not None
        assert result.year == 2024

    def test_year_1900_plus(self):
        result = parse_tle_epoch("98001.00000000")
        assert result is not None
        assert result.year == 1998

    def test_invalid(self):
        assert parse_tle_epoch("XXXXX") is None

    def test_empty(self):
        assert parse_tle_epoch("") is None


# -- parse_tle_text -----------------------------------------------------------


class TestParseTleText:
    def test_single_satellite(self):
        result = parse_tle_text(TLE_TEXT)
        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"
        assert result[0].norad_id == 25544

    def test_multiple_satellites(self):
        double = (
            TLE_TEXT
            + f"""NOAA 15
{TLE_LINE1}
{TLE_LINE2}
"""
        )
        result = parse_tle_text(double)
        assert len(result) == 2

    def test_empty_text(self):
        assert parse_tle_text("") == []
        assert parse_tle_text("   \n  \n  ") == []

    def test_invalid_tle_skipped(self):
        bad_line1 = TLE_LINE1[:68] + str((int(TLE_LINE1[68]) + 1) % 10)
        bad_text = f"""BAD SAT
{bad_line1}
{TLE_LINE2}
"""
        result = parse_tle_text(bad_text)
        assert len(result) == 0


# -- fetch_tle ----------------------------------------------------------------


class TestFetchTle:
    async def test_cache_hit(self, cache):
        sat_data = [
            Satellite(
                name="ISS",
                norad_id=25544,
                intl_designator="1998-067A",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ).to_dict()
        ]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)

        result = await fetch_tle(cache, "stations")
        assert len(result) == 1
        assert result[0].norad_id == 25544

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_cache_miss_fetches(self, mock_req, cache):
        mock_resp = MagicMock()
        mock_resp.text = TLE_TEXT
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_ctx = AsyncMock()
            mock_client_cls.return_value.__aenter__ = mock_ctx
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = MagicMock()

            result = await fetch_tle(cache, "stations")

        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"
        # Verify cached
        cached = await cache.get("celestrak", "stations")
        assert cached is not None

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_stale_fallback(self, mock_req, cache):
        # Pre-populate and expire
        sat_data = [
            Satellite(
                name="ISS",
                norad_id=25544,
                intl_designator="1998-067A",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ).to_dict()
        ]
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

            result = await fetch_tle(cache, "stations")

        assert len(result) == 1
        assert result[0].name == "ISS"

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_force_refresh(self, mock_req, cache):
        old_data = [
            Satellite(
                name="OLD",
                norad_id=1,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ).to_dict()
        ]
        await cache.set("celestrak", "stations", old_data, ttl=3600)

        mock_resp = MagicMock()
        mock_resp.text = TLE_TEXT
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await fetch_tle(cache, "stations", force_refresh=True)

        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_uses_format_tle(self, mock_req, cache):
        """Verify fetch_tle requests FORMAT=tle (not json) from Celestrak."""
        mock_resp = MagicMock()
        mock_resp.text = TLE_TEXT
        mock_req.return_value = mock_resp

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            await fetch_tle(cache, "stations")

        call_args = mock_req.call_args
        url = call_args[0][1] if len(call_args[0]) > 1 else call_args[1].get("url", "")
        assert "FORMAT=tle" in url
        assert "FORMAT=json" not in url

    @patch("backend.shared.data_sources.celestrak._request_with_retry")
    async def test_raises_when_no_stale_cache(self, mock_req, cache):
        """#160: ConnectError without stale cache must raise CelestrakFetchError."""
        mock_req.side_effect = httpx.ConnectError("offline")

        with patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_client_cls:
            mock_client_cls.return_value.__aenter__ = AsyncMock()
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            with pytest.raises(CelestrakFetchError, match="no stale cache"):
                await fetch_tle(cache, "stations")

    async def test_unknown_category(self, cache):
        result = await fetch_tle(cache, "nonexistent_category_xyz")
        assert result == []

    async def test_limit(self, cache):
        sat_data = [
            Satellite(
                name=f"SAT{i}",
                norad_id=i,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ).to_dict()
            for i in range(1, 11)
        ]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)
        result = await fetch_tle(cache, "stations", limit=3)
        assert len(result) == 3


# -- fetch_iss ----------------------------------------------------------------


class TestFetchIss:
    async def test_found(self, cache):
        sat_data = [
            Satellite(
                name="ISS (ZARYA)",
                norad_id=25544,
                intl_designator="1998-067A",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ).to_dict(),
            Satellite(
                name="TIANGONG",
                norad_id=48274,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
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

    @patch("backend.shared.data_sources.celestrak.fetch_tle")
    async def test_fetch_iss_returns_none_on_fetch_error(self, mock_fetch, cache):
        """#160: CelestrakFetchError in fetch_tle -> fetch_iss returns None."""
        mock_fetch.side_effect = CelestrakFetchError("offline")
        result = await fetch_iss(cache)
        assert result is None


# -- fetch_all_categories -----------------------------------------------------


class TestFetchAllCategories:
    async def test_regression_F361_failed_category_logs_warning(self, cache, caplog):
        """F-361: fetch errors per category must log at WARNING, not DEBUG."""
        import logging

        # Pre-populate one category, leave the other missing to force a fetch
        await cache.set(
            "celestrak",
            "stations",
            [
                Satellite(
                    name="ISS",
                    norad_id=25544,
                    intl_designator="",
                    tle_line1=TLE_LINE1,
                    tle_line2=TLE_LINE2,
                ).to_dict()
            ],
            ttl=3600,
        )

        # Patch fetch_tle to raise for "weather" category
        async def _mock_fetch(cache, cat, *, limit=200):
            if cat == "weather":
                raise ConnectionError("offline")
            return await fetch_tle(cache, cat, limit=limit)

        with (
            patch(
                "backend.shared.data_sources.celestrak.fetch_tle",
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
        # Pre-populate two categories
        await cache.set(
            "celestrak",
            "stations",
            [
                Satellite(
                    name="ISS",
                    norad_id=25544,
                    intl_designator="",
                    tle_line1=TLE_LINE1,
                    tle_line2=TLE_LINE2,
                ).to_dict()
            ],
            ttl=3600,
        )
        await cache.set(
            "celestrak",
            "weather",
            [
                Satellite(
                    name="NOAA 15",
                    norad_id=25338,
                    intl_designator="",
                    tle_line1=TLE_LINE1,
                    tle_line2=TLE_LINE2,
                ).to_dict()
            ],
            ttl=3600,
        )

        result = await fetch_all_categories(cache, categories=["stations", "weather"])
        assert len(result) == 2

    async def test_dedup_by_norad(self, cache):
        # Same NORAD ID in two categories
        sat_data = [
            Satellite(
                name="ISS",
                norad_id=25544,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ).to_dict()
        ]
        await cache.set("celestrak", "stations", sat_data, ttl=3600)
        await cache.set("celestrak", "active", sat_data, ttl=3600)

        result = await fetch_all_categories(cache, categories=["stations", "active"])
        assert len(result) == 1


# -- Utilities ----------------------------------------------------------------


class TestUtilities:
    def test_categories_dict(self):
        cats = get_tle_categories()
        assert "stations" in cats
        assert "starlink" in cats

    def test_norad_lookup(self):
        sats = [
            Satellite(
                name="ISS",
                norad_id=25544,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ),
            Satellite(
                name="OTHER",
                norad_id=99999,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ),
        ]
        found = get_satellite_by_norad(25544, sats)
        assert found is not None
        assert found.name == "ISS"
        assert get_satellite_by_norad(11111, sats) is None

    def test_to_dataframe(self):
        sats = [
            Satellite(
                name="ISS",
                norad_id=25544,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
            ),
        ]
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

    def test_missing_tle_skipped(self):
        entry = _make_gp_entry()
        entry["TLE_LINE1"] = ""
        assert _parse_gp_json([entry]) == []

    def test_invalid_norad_skipped(self):
        entry = _make_gp_entry()
        entry["NORAD_CAT_ID"] = None
        assert _parse_gp_json([entry]) == []


class TestReconstructSatellites:
    def test_valid(self):
        data = [
            Satellite(
                name="ISS",
                norad_id=25544,
                intl_designator="",
                tle_line1=TLE_LINE1,
                tle_line2=TLE_LINE2,
                epoch=datetime(2024, 2, 14),
            ).to_dict()
        ]
        result = _reconstruct_satellites(data)
        assert len(result) == 1
        assert result[0].epoch is not None

    def test_empty_and_none(self):
        assert _reconstruct_satellites(None) == []
        assert _reconstruct_satellites([]) == []

"""Tests for backend.shared.data_sources.satellite_fetcher -- Celestrak/SpaceTrack fallback."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.satellite_fetcher import (
    _SPACETRACK_FALLBACK,
    fetch_satellites,
    spaceobject_to_satellite,
)
from backend.shared.data_sources.spacetrack import SpaceObject

VALID_TLE1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9997"
VALID_TLE2 = "2 25544  51.6400 208.9163 0006703  35.1580 325.0249 15.49710558999990"


def _make_satellite(name: str = "ISS", norad_id: int = 25544) -> Satellite:
    return Satellite(
        name=name,
        norad_id=norad_id,
        intl_designator="1998-067A",
        tle_line1=VALID_TLE1,
        tle_line2=VALID_TLE2,
        epoch=datetime(2024, 1, 1, tzinfo=UTC),
    )


def _make_spaceobject(name: str = "ISS", norad_id: int = 25544) -> SpaceObject:
    return SpaceObject(
        name=name,
        norad_id=norad_id,
        intl_designator="1998-067A",
        object_type="PAYLOAD",
        country="US",
        launch_date="1998-11-20",
        tle_line1=VALID_TLE1,
        tle_line2=VALID_TLE2,
        rcs_size="LARGE",
        epoch=datetime(2024, 1, 1, tzinfo=UTC),
    )


# -- spaceobject_to_satellite ------------------------------------------------


class TestSpaceObjectToSatellite:
    def test_conversion(self):
        obj = _make_spaceobject()
        sat = spaceobject_to_satellite(obj)
        assert isinstance(sat, Satellite)
        assert sat.name == "ISS"
        assert sat.norad_id == 25544
        assert sat.tle_line1 == VALID_TLE1
        assert sat.tle_line2 == VALID_TLE2
        assert sat.epoch == obj.epoch

    def test_none_epoch(self):
        obj = _make_spaceobject()
        obj.epoch = None
        sat = spaceobject_to_satellite(obj)
        assert sat.epoch is None


# -- fetch_satellites ---------------------------------------------------------


class TestFetchSatellites:
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_tle")
    async def test_celestrak_ok_returns_data(self, mock_fetch_tle, cache):
        """When Celestrak returns data, use it directly (no fallback)."""
        mock_fetch_tle.return_value = [_make_satellite()]
        result = await fetch_satellites(cache, "stations")
        assert len(result) == 1
        assert result[0].name == "ISS"

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_tle")
    async def test_celestrak_empty_triggers_fallback(self, mock_fetch_tle, mock_spacetrack, cache):
        """When Celestrak returns empty, fallback to Space-Track."""
        mock_fetch_tle.return_value = []
        mock_spacetrack.return_value = [_make_satellite(name="ISS-ST")]
        result = await fetch_satellites(cache, "stations")
        assert len(result) == 1
        assert result[0].name == "ISS-ST"
        mock_spacetrack.assert_awaited_once()

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_tle")
    async def test_celestrak_exception_triggers_fallback(
        self, mock_fetch_tle, mock_spacetrack, cache
    ):
        """When Celestrak raises, fallback to Space-Track."""
        mock_fetch_tle.side_effect = ConnectionError("offline")
        mock_spacetrack.return_value = [_make_satellite(name="ISS-ST")]
        result = await fetch_satellites(cache, "stations")
        assert len(result) == 1

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_tle")
    async def test_both_fail_returns_empty(self, mock_fetch_tle, mock_spacetrack, cache):
        """When both sources fail, return empty list."""
        mock_fetch_tle.return_value = []
        mock_spacetrack.return_value = []
        result = await fetch_satellites(cache, "stations")
        assert result == []

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_tle")
    async def test_both_exception_returns_empty(self, mock_fetch_tle, mock_spacetrack, cache):
        """When both sources raise, return empty list."""
        mock_fetch_tle.side_effect = ConnectionError("offline")
        mock_spacetrack.side_effect = RuntimeError("circuit breaker")
        result = await fetch_satellites(cache, "stations")
        assert result == []

    @patch("backend.shared.data_sources.satellite_fetcher.fetch_tle")
    async def test_celestrak_ok_no_fallback_call(self, mock_fetch_tle, cache):
        """When Celestrak succeeds, Space-Track should NOT be called."""
        mock_fetch_tle.return_value = [_make_satellite()]
        with patch(
            "backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack"
        ) as mock_st:
            await fetch_satellites(cache, "stations")
            mock_st.assert_not_awaited()


# -- Category mapping --------------------------------------------------------


class TestCategoryMapping:
    def test_all_celestrak_categories_have_mapping(self):
        """Every Celestrak category should have an entry in the fallback map."""
        from backend.shared.data_sources.celestrak import TLE_CATEGORIES

        for cat in TLE_CATEGORIES:
            assert cat in _SPACETRACK_FALLBACK, f"Missing fallback mapping for '{cat}'"

    def test_no_fallback_categories_are_none(self):
        """Categories with no Space-Track equivalent should be None."""
        assert _SPACETRACK_FALLBACK["weather"] is None
        assert _SPACETRACK_FALLBACK["visual"] is None
        assert _SPACETRACK_FALLBACK["noaa"] is None

    async def test_no_fallback_category_logs_warning(self, cache, caplog):
        """Categories without fallback mapping should log a warning."""
        import logging

        from backend.shared.data_sources.satellite_fetcher import (
            _fetch_from_spacetrack,
        )

        with caplog.at_level(
            logging.WARNING,
            logger="backend.shared.data_sources.satellite_fetcher",
        ):
            result = await _fetch_from_spacetrack(cache, "weather", 100)

        assert result == []
        assert any("weather" in r.message for r in caplog.records)

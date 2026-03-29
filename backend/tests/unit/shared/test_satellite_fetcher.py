"""Tests for backend.shared.data_sources.satellite_fetcher -- Celestrak/SpaceTrack fallback."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.satellite_fetcher import (
    _RECATEGORIZE_SQL,
    _SPACETRACK_FALLBACK,
    _dedup_by_norad_id,
    _needs_recategorization,
    fetch_satellites,
    recategorize_spacetrack_entries,
    spaceobject_to_satellite,
)
from backend.shared.data_sources.spacetrack import SpaceObject

pytestmark = pytest.mark.unit

_ISS_OMM: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00",
    "MEAN_MOTION": 15.4971,
    "ECCENTRICITY": 0.0006703,
    "INCLINATION": 51.64,
    "RA_OF_ASC_NODE": 208.9163,
    "ARG_OF_PERICENTER": 35.158,
    "MEAN_ANOMALY": 325.0249,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
}


def _make_satellite(name: str = "ISS", norad_id: int = 25544) -> Satellite:
    return Satellite(
        name=name,
        norad_id=norad_id,
        intl_designator="1998-067A",
        omm=dict(_ISS_OMM),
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
        rcs_size="LARGE",
        omm=dict(_ISS_OMM),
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
        assert sat.omm["MEAN_MOTION"] == 15.4971
        assert sat.epoch == obj.epoch

    def test_none_epoch(self):
        obj = _make_spaceobject()
        obj.epoch = None
        sat = spaceobject_to_satellite(obj)
        assert sat.epoch is None


# -- fetch_satellites ---------------------------------------------------------


class TestFetchSatellites:
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_celestrak_ok_returns_data(self, mock_fetch, cache):
        """When Celestrak returns data, use it directly (no fallback)."""
        mock_fetch.return_value = [_make_satellite()]
        result = await fetch_satellites(cache, "stations")
        assert len(result) == 1
        assert result[0].name == "ISS"

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_celestrak_empty_triggers_fallback(self, mock_fetch, mock_spacetrack, cache):
        """When Celestrak returns empty, fallback to Space-Track."""
        mock_fetch.return_value = []
        mock_spacetrack.return_value = [_make_satellite(name="ISS-ST")]
        result = await fetch_satellites(cache, "stations")
        assert len(result) == 1
        assert result[0].name == "ISS-ST"
        mock_spacetrack.assert_awaited_once()

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_celestrak_exception_triggers_fallback(self, mock_fetch, mock_spacetrack, cache):
        """When Celestrak raises, fallback to Space-Track."""
        mock_fetch.side_effect = ConnectionError("offline")
        mock_spacetrack.return_value = [_make_satellite(name="ISS-ST")]
        result = await fetch_satellites(cache, "stations")
        assert len(result) == 1

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_both_fail_returns_empty(self, mock_fetch, mock_spacetrack, cache):
        """When both sources fail, return empty list."""
        mock_fetch.return_value = []
        mock_spacetrack.return_value = []
        result = await fetch_satellites(cache, "stations")
        assert result == []

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_both_exception_returns_empty(self, mock_fetch, mock_spacetrack, cache):
        """When both sources raise, return empty list."""
        mock_fetch.side_effect = ConnectionError("offline")
        mock_spacetrack.side_effect = RuntimeError("circuit breaker")
        result = await fetch_satellites(cache, "stations")
        assert result == []

    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_celestrak_ok_no_fallback_call(self, mock_fetch, cache):
        """When Celestrak succeeds, Space-Track should NOT be called."""
        mock_fetch.return_value = [_make_satellite()]
        with patch(
            "backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack"
        ) as mock_st:
            await fetch_satellites(cache, "stations")
            mock_st.assert_not_awaited()


# -- Category mapping --------------------------------------------------------


class TestCategoryMapping:
    def test_all_celestrak_categories_have_mapping(self):
        """Every Celestrak category should have an entry in the fallback map."""
        from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES

        for cat in SATELLITE_CATEGORIES:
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


# -- Dedup by NORAD ID -------------------------------------------------------


class TestDedupByNoradId:
    def test_no_duplicates(self):
        sats = [_make_satellite("A", 1), _make_satellite("B", 2)]
        result = _dedup_by_norad_id(sats)
        assert len(result) == 2

    def test_removes_duplicates(self):
        sats = [_make_satellite("A", 1), _make_satellite("B", 1), _make_satellite("C", 2)]
        result = _dedup_by_norad_id(sats)
        assert len(result) == 2
        assert result[0].name == "A"  # first occurrence kept
        assert result[1].name == "C"

    def test_empty_list(self):
        assert _dedup_by_norad_id([]) == []


# -- source parameter --------------------------------------------------------


class TestFetchSatellitesSourceParam:
    """#174: source parameter routes to the correct data source."""

    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_source_celestrak_default(self, mock_celestrak, cache):
        """Default source='celestrak' uses existing Celestrak-first behavior."""
        mock_celestrak.return_value = [_make_satellite()]
        result = await fetch_satellites(cache, "active")
        assert len(result) == 1
        mock_celestrak.assert_awaited_once()

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    async def test_source_spacetrack(self, mock_st_catalog, cache):
        """source='spacetrack' uses SpaceTrack comprehensive catalog."""
        mock_st_catalog.return_value = [_make_satellite(name="ST-SAT")]
        result = await fetch_satellites(cache, "active", source="spacetrack")
        assert len(result) == 1
        assert result[0].name == "ST-SAT"
        mock_st_catalog.assert_awaited_once()

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    async def test_source_spacetrack_failure_returns_empty(self, mock_st_catalog, cache):
        """source='spacetrack' with failure returns empty list."""
        mock_st_catalog.side_effect = RuntimeError("auth failed")
        result = await fetch_satellites(cache, "active", source="spacetrack")
        assert result == []

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_source_combined_merges(self, mock_celestrak, mock_st_catalog, cache):
        """source='combined' merges Celestrak + SpaceTrack, deduped by NORAD ID."""
        mock_celestrak.return_value = [
            _make_satellite("ISS-CT", 25544),
            _make_satellite("CSS-CT", 48274),
        ]
        mock_st_catalog.return_value = [
            _make_satellite("ISS-ST", 25544),  # duplicate NORAD
            _make_satellite("STARLINK-ST", 99999),  # new
        ]
        result = await fetch_satellites(cache, "active", source="combined")
        assert len(result) == 3
        norad_ids = [s.norad_id for s in result]
        assert norad_ids == [25544, 48274, 99999]
        # Celestrak version kept for duplicate
        assert result[0].name == "ISS-CT"

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_source_combined_celestrak_fails_graceful(
        self, mock_celestrak, mock_st_catalog, cache
    ):
        """source='combined' with Celestrak failure still returns SpaceTrack data."""
        mock_celestrak.side_effect = ConnectionError("offline")
        mock_st_catalog.return_value = [_make_satellite("ST-ONLY", 99999)]
        result = await fetch_satellites(cache, "active", source="combined")
        assert len(result) == 1
        assert result[0].name == "ST-ONLY"

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_source_combined_spacetrack_fails_graceful(
        self, mock_celestrak, mock_st_catalog, cache
    ):
        """source='combined' with SpaceTrack failure still returns Celestrak data."""
        mock_celestrak.return_value = [_make_satellite("CT-ONLY", 25544)]
        mock_st_catalog.side_effect = RuntimeError("auth failed")
        result = await fetch_satellites(cache, "active", source="combined")
        assert len(result) == 1
        assert result[0].name == "CT-ONLY"

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_source_combined_both_fail_returns_empty(
        self, mock_celestrak, mock_st_catalog, cache
    ):
        """source='combined' with both failures returns empty list."""
        mock_celestrak.side_effect = ConnectionError("offline")
        mock_st_catalog.side_effect = RuntimeError("auth failed")
        result = await fetch_satellites(cache, "active", source="combined")
        assert result == []

    @patch("backend.shared.data_sources.satellite_fetcher._fetch_from_spacetrack_catalog")
    @patch("backend.shared.data_sources.satellite_fetcher.fetch_celestrak")
    async def test_source_combined_respects_limit(self, mock_celestrak, mock_st_catalog, cache):
        """source='combined' respects the limit parameter after merge."""
        mock_celestrak.return_value = [_make_satellite(f"CT-{i}", i) for i in range(5)]
        mock_st_catalog.return_value = [_make_satellite(f"ST-{i}", i + 100) for i in range(5)]
        result = await fetch_satellites(cache, "active", limit=7, source="combined")
        assert len(result) == 7


# -- SpaceTrack not configured (graceful degradation) -------------------------


class TestSpaceTrackNotConfigured:
    """#174: SpaceTrack not configured -> graceful degradation."""

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_spacetrack_source_not_configured_returns_empty(self, mock_cls, cache):
        """source='spacetrack' with no credentials returns empty list."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=False)
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        result = await fetch_satellites(cache, "active", source="spacetrack")
        assert result == []


# -- _fetch_from_spacetrack (internal function, L69-87) -----------------------


class TestFetchFromSpacetrack:
    """Cover the SpaceTrackClient context manager and method routing."""

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_method_type(self, mock_cls, cache):
        """method='type' calls fetch_tle_by_type."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.__aenter__.return_value = mock_client
        mock_client.fetch_tle_by_type = AsyncMock(return_value=[_make_spaceobject()])
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack

        result = await _fetch_from_spacetrack(cache, "active", 100)
        assert len(result) == 1
        assert isinstance(result[0], Satellite)
        mock_client.fetch_tle_by_type.assert_awaited_once_with("PAYLOAD", limit=100)

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_method_name(self, mock_cls, cache):
        """method='name' calls fetch_by_name_pattern for each pattern."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.__aenter__.return_value = mock_client
        mock_client.fetch_by_name_pattern = AsyncMock(return_value=[_make_spaceobject()])
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack

        result = await _fetch_from_spacetrack(cache, "starlink", 100)
        assert len(result) == 1
        mock_client.fetch_by_name_pattern.assert_awaited_once_with("STARLINK~~", limit=100)

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_method_name_multiple_patterns(self, mock_cls, cache):
        """GPS has multiple comma-separated patterns."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.__aenter__.return_value = mock_client
        mock_client.fetch_by_name_pattern = AsyncMock(return_value=[_make_spaceobject()])
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack

        result = await _fetch_from_spacetrack(cache, "gps-ops", 100)
        assert len(result) <= 100
        assert mock_client.fetch_by_name_pattern.await_count == 2

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_method_norad_ids(self, mock_cls, cache):
        """method='norad_ids' calls fetch_by_norad_ids with parsed IDs."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.__aenter__.return_value = mock_client
        mock_client.fetch_by_norad_ids = AsyncMock(
            return_value=[_make_spaceobject("ISS", 25544), _make_spaceobject("CSS", 48274)]
        )
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack

        result = await _fetch_from_spacetrack(cache, "stations", 100)
        assert len(result) == 2
        mock_client.fetch_by_norad_ids.assert_awaited_once_with([25544, 48274])

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_not_configured_returns_empty(self, mock_cls, cache):
        """SpaceTrack not configured -> empty list, no fetch calls."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=False)
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack

        result = await _fetch_from_spacetrack(cache, "active", 100)
        assert result == []


# -- _fetch_from_spacetrack_catalog (L90-100) ---------------------------------


class TestFetchFromSpacetrackCatalog:
    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_catalog_success(self, mock_cls, cache):
        """Successful catalog fetch converts SpaceObjects to Satellites."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.__aenter__.return_value = mock_client
        mock_client.fetch_comprehensive_catalog = AsyncMock(
            return_value=[_make_spaceobject("SAT-1", 1), _make_spaceobject("SAT-2", 2)]
        )
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack_catalog

        result = await _fetch_from_spacetrack_catalog(cache, 10)
        assert len(result) == 2
        assert all(isinstance(s, Satellite) for s in result)

    @patch("backend.shared.data_sources.satellite_fetcher.SpaceTrackClient")
    async def test_catalog_respects_limit(self, mock_cls, cache):
        """Result is truncated to limit."""
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.__aenter__.return_value = mock_client
        mock_client.fetch_comprehensive_catalog = AsyncMock(
            return_value=[_make_spaceobject(f"SAT-{i}", i) for i in range(20)]
        )
        mock_cls.return_value = mock_client

        from backend.shared.data_sources.satellite_fetcher import _fetch_from_spacetrack_catalog

        result = await _fetch_from_spacetrack_catalog(cache, 5)
        assert len(result) == 5


# -- ensure_catalog_populated (L205-252) --------------------------------------


class TestEnsureCatalogPopulated:
    """Bootstrap function that populates DB from external APIs."""

    _REPO_PATH = "backend.shared.data_sources.satellite_repository.SatelliteRepository"
    _CATALOG_PATH = "backend.shared.data_sources.models.SatelliteCatalog"
    _CZML_PATH = "backend.shared.orbital.czml_precomputer.CZMLPrecomputer"
    _FETCH_PATH = "backend.shared.data_sources.satellite_fetcher.fetch_celestrak"
    _CATS_PATH = "backend.shared.data_sources.satellite_fetcher.SATELLITE_CATEGORIES"

    _NEEDS_RECAT_PATH = "backend.shared.data_sources.satellite_fetcher._needs_recategorization"
    _RECAT_PATH = "backend.shared.data_sources.satellite_fetcher.recategorize_spacetrack_entries"

    @patch(_FETCH_PATH)
    async def test_skips_when_catalog_not_empty_and_no_recategorization_needed(self, mock_fetch):
        """If repo.count() > 0 and no recategorization needed, skip entirely."""
        mock_db = AsyncMock()
        mock_cache = MagicMock()

        with (
            patch(self._REPO_PATH) as MockRepo,
            patch(self._NEEDS_RECAT_PATH, return_value=False),
        ):
            mock_repo = AsyncMock()
            mock_repo.count = AsyncMock(return_value=500)
            MockRepo.return_value = mock_repo

            from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

            await ensure_catalog_populated(mock_db, mock_cache)

        mock_fetch.assert_not_awaited()

    @patch(_FETCH_PATH)
    async def test_recategorizes_when_catalog_populated_but_needs_fix(self, mock_fetch):
        """GH-528: if catalog is populated but has uncategorized SpaceTrack entries, fix them."""
        mock_db = AsyncMock()
        mock_cache = MagicMock()

        with (
            patch(self._REPO_PATH) as MockRepo,
            patch(self._NEEDS_RECAT_PATH, return_value=True),
            patch(self._RECAT_PATH, return_value=500) as mock_recat,
        ):
            mock_repo = AsyncMock()
            mock_repo.count = AsyncMock(return_value=30000)
            MockRepo.return_value = mock_repo

            from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

            await ensure_catalog_populated(mock_db, mock_cache)

        mock_fetch.assert_not_awaited()
        mock_recat.assert_awaited_once_with(mock_db)
        mock_db.commit.assert_awaited_once()

    @patch(_CATS_PATH, ["stations"])
    @patch(_FETCH_PATH)
    async def test_bootstraps_empty_catalog(self, mock_fetch):
        """Empty catalog triggers fetch + upsert for each category."""
        mock_db = AsyncMock()
        mock_cache = MagicMock()
        sat = _make_satellite()

        mock_fetch.return_value = [sat]

        with (
            patch(self._REPO_PATH) as MockRepo,
            patch(self._CATALOG_PATH) as MockCatalog,
            patch(self._CZML_PATH) as MockPrecomputer,
        ):
            mock_repo = AsyncMock()
            mock_repo.count = AsyncMock(side_effect=[0, 0])
            mock_repo.upsert_batch = AsyncMock(return_value=1)
            MockRepo.return_value = mock_repo

            mock_entry = MagicMock()
            MockCatalog.from_satellite = MagicMock(return_value=mock_entry)

            mock_precomputer = AsyncMock()
            mock_precomputer.precompute_all = AsyncMock(return_value=[])
            MockPrecomputer.return_value = mock_precomputer

            from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

            await ensure_catalog_populated(mock_db, mock_cache)

        mock_fetch.assert_awaited_once()
        mock_repo.upsert_batch.assert_awaited_once()
        mock_db.commit.assert_awaited_once()

    @patch(_CATS_PATH, ["stations"])
    @patch(_FETCH_PATH)
    async def test_bootstrap_all_fetches_fail(self, mock_fetch):
        """When all category fetches fail, log warning (0 satellites)."""
        mock_db = AsyncMock()
        mock_cache = MagicMock()

        mock_fetch.side_effect = ConnectionError("offline")

        with patch(self._REPO_PATH) as MockRepo:
            mock_repo = AsyncMock()
            mock_repo.count = AsyncMock(side_effect=[0, 0])
            MockRepo.return_value = mock_repo

            from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

            await ensure_catalog_populated(mock_db, mock_cache)

        mock_db.commit.assert_not_awaited()

    @patch(_CATS_PATH, ["stations"])
    @patch(_FETCH_PATH)
    async def test_bootstrap_czml_precompute_errors(self, mock_fetch):
        """CZML precompute errors are logged but don't fail bootstrap."""
        mock_db = AsyncMock()
        mock_cache = MagicMock()
        sat = _make_satellite()

        mock_fetch.return_value = [sat]

        with (
            patch(self._REPO_PATH) as MockRepo,
            patch(self._CATALOG_PATH) as MockCatalog,
            patch(self._CZML_PATH) as MockPrecomputer,
        ):
            mock_repo = AsyncMock()
            mock_repo.count = AsyncMock(side_effect=[0, 0])
            mock_repo.upsert_batch = AsyncMock(return_value=1)
            MockRepo.return_value = mock_repo

            MockCatalog.from_satellite = MagicMock(return_value=MagicMock())

            mock_precomputer = AsyncMock()
            mock_precomputer.precompute_all = AsyncMock(return_value=["error1", "error2"])
            MockPrecomputer.return_value = mock_precomputer

            from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

            await ensure_catalog_populated(mock_db, mock_cache)

        mock_db.commit.assert_awaited_once()

    @patch(_CATS_PATH, ["stations"])
    @patch(_FETCH_PATH)
    async def test_bootstrap_czml_precompute_exception(self, mock_fetch):
        """CZML precompute exception is caught and logged."""
        mock_db = AsyncMock()
        mock_cache = MagicMock()
        sat = _make_satellite()

        mock_fetch.return_value = [sat]

        with (
            patch(self._REPO_PATH) as MockRepo,
            patch(self._CATALOG_PATH) as MockCatalog,
            patch(self._CZML_PATH) as MockPrecomputer,
        ):
            mock_repo = AsyncMock()
            mock_repo.count = AsyncMock(side_effect=[0, 0])
            mock_repo.upsert_batch = AsyncMock(return_value=1)
            MockRepo.return_value = mock_repo

            MockCatalog.from_satellite = MagicMock(return_value=MagicMock())

            mock_precomputer = AsyncMock()
            mock_precomputer.precompute_all = AsyncMock(side_effect=RuntimeError("CZML boom"))
            MockPrecomputer.return_value = mock_precomputer

            from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

            await ensure_catalog_populated(mock_db, mock_cache)

        mock_db.commit.assert_awaited_once()


# -- recategorize_spacetrack_entries (GH-528) ---------------------------------


class TestRecategorizeSpacetrackEntries:
    """GH-528: SQL-based recategorization of SpaceTrack entries."""

    async def test_executes_sql_and_returns_rowcount(self):
        """recategorize_spacetrack_entries executes SQL and returns rowcount."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.rowcount = 29846
        mock_db.execute = AsyncMock(return_value=mock_result)

        count = await recategorize_spacetrack_entries(mock_db)

        assert count == 29846
        mock_db.execute.assert_awaited_once_with(_RECATEGORIZE_SQL)

    async def test_returns_zero_when_no_rows_affected(self):
        """Returns 0 when no rows match (already categorized)."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.rowcount = 0
        mock_db.execute = AsyncMock(return_value=mock_result)

        count = await recategorize_spacetrack_entries(mock_db)

        assert count == 0


class TestNeedsRecategorization:
    """GH-528: detection of SpaceTrack entries missing Celestrak categories."""

    async def test_returns_true_when_uncategorized_payloads_exist(self):
        """Returns True when PAYLOAD entries have only ['spacetrack']."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=True)
        mock_db.execute = AsyncMock(return_value=mock_result)

        assert await _needs_recategorization(mock_db) is True

    async def test_returns_false_when_all_categorized(self):
        """Returns False when no PAYLOAD entries are missing categories."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=False)
        mock_db.execute = AsyncMock(return_value=mock_result)

        assert await _needs_recategorization(mock_db) is False

    async def test_returns_true_when_uncategorized_debris_exist(self):
        """GH-547: Returns True when DEBRIS entries have only ['spacetrack']."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=True)
        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await _needs_recategorization(mock_db)
        assert result is True
        # Verify the SQL checks for DEBRIS and ROCKET BODY (not just PAYLOAD)
        sql_text = str(mock_db.execute.call_args[0][0].text)
        assert "DEBRIS" in sql_text
        assert "ROCKET BODY" in sql_text

    async def test_returns_true_when_uncategorized_rocket_body_exist(self):
        """GH-547: Returns True when ROCKET BODY entries have only ['spacetrack']."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=True)
        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await _needs_recategorization(mock_db)
        assert result is True
        sql_text = str(mock_db.execute.call_args[0][0].text)
        assert "IN ('PAYLOAD', 'DEBRIS', 'ROCKET BODY')" in sql_text

    async def test_sql_includes_empty_categories(self):
        """GH-547: _needs_recategorization SQL also detects rows with categories = '{}'."""
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=False)
        mock_db.execute = AsyncMock(return_value=mock_result)

        await _needs_recategorization(mock_db)
        sql_text = str(mock_db.execute.call_args[0][0].text)
        assert "categories = '{}'" in sql_text


class TestRecategorizeSQLIncludesEmptyCategories:
    """GH-547: _RECATEGORIZE_SQL WHERE clause includes empty categories."""

    def test_recategorize_sql_includes_empty_categories(self):
        """The WHERE clause must match rows with categories = '{}'."""
        sql_text = str(_RECATEGORIZE_SQL.text)
        assert "OR categories = '{}'" in sql_text

"""Tests for OrbitalDataService -- local DB reads (#308) + error handling (#163)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.exceptions import ServiceUnavailableError
from backend.modules.launch_risk.orbital_data import OrbitalDataService

_ISS_OMM = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "NORAD_CAT_ID": 25544,
    "MEAN_MOTION": 15.4891,
    "ECCENTRICITY": 0.0001402,
    "INCLINATION": 51.6436,
    "RA_OF_ASC_NODE": 213.5765,
    "ARG_OF_PERICENTER": 304.2495,
    "MEAN_ANOMALY": 203.4543,
    "EPOCH": "2024-02-14T13:10:30",
    "BSTAR": 0.000030374,
    "MEAN_MOTION_DOT": 0.00001067,
    "MEAN_MOTION_DDOT": 0.0,
}


def _make_satellite(norad_id: int = 25544, name: str = "ISS"):
    sat = MagicMock()
    sat.name = name
    sat.norad_id = norad_id
    sat.omm = dict(_ISS_OMM)
    sat.to_dict = lambda: {"name": name, "norad_id": norad_id, "omm": dict(_ISS_OMM)}
    return sat


def _make_catalog_entry(norad_id: int = 25544, name: str = "ISS"):
    entry = MagicMock()
    entry.norad_id = norad_id
    entry.object_name = name
    entry.to_satellite.return_value = _make_satellite(norad_id, name)
    return entry


def _build_svc(entries: list | None = None, *, catalog_empty: bool = False) -> OrbitalDataService:
    """Build OrbitalDataService with mocked deps and repo."""
    db = AsyncMock()
    cache = MagicMock()
    svc = OrbitalDataService(db=db, cache=cache)
    mock_repo = MagicMock()
    mock_repo.get_by_category = AsyncMock(return_value=entries or [])
    mock_repo.get_by_norad_ids = AsyncMock(return_value=entries or [])
    mock_repo.count = AsyncMock(return_value=0 if catalog_empty else 1000)
    svc._repo = mock_repo
    return svc


ORBIT = {"alt_min": 300.0, "alt_max": 500.0}
LAUNCH_DT = datetime(2026, 3, 20, tzinfo=UTC)


class TestFetchAndFilterFromDB:
    """#308: fetch_and_filter_orbital_data reads from local PostgreSQL catalog."""

    async def test_reads_from_repo(self):
        """Uses SatelliteRepository.get_by_category instead of external API."""
        svc = _build_svc([_make_catalog_entry()])

        _objects, warnings = await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)

        svc._repo.get_by_category.assert_awaited_once_with("active", limit=200)
        assert warnings == []

    @patch(
        "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
        new_callable=AsyncMock,
    )
    async def test_empty_catalog_returns_warning(self, _mock_bootstrap):
        """Empty catalog returns empty list with warning."""
        svc = _build_svc([], catalog_empty=True)

        objects, warnings = await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)

        assert objects == []
        assert any("unavailable" in w for w in warnings)


class TestFetchAndFilterErrorHandling:
    """#163: specific exception handling (no catch-all)."""

    async def test_known_error_returns_warnings(self):
        """ServiceUnavailableError is caught and produces warnings."""
        svc = _build_svc()
        svc._repo.get_by_category = AsyncMock(side_effect=ServiceUnavailableError("test error"))

        objects, warnings = await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)

        assert objects == []
        assert any("Satellite data unavailable" in w for w in warnings)

    async def test_unknown_error_propagates(self):
        """Unknown errors (TypeError) must NOT be caught -- they propagate."""
        svc = _build_svc()
        svc._repo.get_by_category = AsyncMock(side_effect=TypeError("unexpected bug"))

        with pytest.raises(TypeError, match="unexpected bug"):
            await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)


class TestFilterOrbitalObjects:
    """#308: filter_orbital_objects reads from local DB."""

    async def test_reads_from_repo(self):
        svc = _build_svc([_make_catalog_entry()])

        await svc.filter_orbital_objects(alt_min=200, alt_max=600)

        svc._repo.get_by_category.assert_awaited_once_with("active", limit=200)


class TestGetTleByCategory:
    """#308: get_tle_by_category reads from local DB."""

    async def test_reads_from_repo(self):
        svc = _build_svc([_make_catalog_entry()])

        result = await svc.get_tle_by_category("stations", limit=100)

        svc._repo.get_by_category.assert_awaited_once_with("stations", limit=100)
        assert result["category"] == "stations"
        assert result["count"] == 1

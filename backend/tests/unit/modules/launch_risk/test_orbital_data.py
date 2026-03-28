"""Tests for OrbitalDataService -- local DB reads (#308) + error handling (#163)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.exceptions import ServiceUnavailableError
from backend.modules.launch_risk.orbital_data import OrbitalDataService

pytestmark = pytest.mark.unit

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

        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 420.0),
        ):
            await svc.filter_orbital_objects(alt_min=200, alt_max=600)

        svc._repo.get_by_category.assert_awaited_once_with("active", limit=200)

    async def test_uses_sgp4_propagation(self):
        """#166: filter_orbital_objects uses SGP4, same as fetch_and_filter."""
        svc = _build_svc([_make_catalog_entry()])

        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 420.0),
        ) as mock_pos:
            result = await svc.filter_orbital_objects(alt_min=300, alt_max=500)

        mock_pos.assert_called_once()
        assert len(result) == 1
        assert result[0]["alt_km"] == 420.0
        assert result[0]["lat"] == 51.6
        assert result[0]["lon"] == -0.1

    async def test_applies_150km_margin(self):
        """#166: consistent +-150km margin with fetch_and_filter_orbital_data."""
        svc = _build_svc([_make_catalog_entry()])

        # alt=640 is outside [300, 500] but inside [300-150, 500+150] = [150, 650]
        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 640.0),
        ):
            result = await svc.filter_orbital_objects(alt_min=300, alt_max=500)

        assert len(result) == 1
        assert result[0]["alt_km"] == 640.0

    async def test_excludes_outside_margin(self):
        """Objects beyond the +-150km margin are excluded."""
        svc = _build_svc([_make_catalog_entry()])

        # alt=700 is outside [300-150, 500+150] = [150, 650]
        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 700.0),
        ):
            result = await svc.filter_orbital_objects(alt_min=300, alt_max=500)

        assert len(result) == 0

    async def test_skips_failed_propagation(self):
        """Objects where SGP4 fails (returns None) are skipped."""
        svc = _build_svc([_make_catalog_entry()])

        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=None,
        ):
            result = await svc.filter_orbital_objects(alt_min=200, alt_max=600)

        assert len(result) == 0


class TestObjectTypeFallback:
    """#479: use DB object_type when present, heuristic as fallback only."""

    async def test_preserves_db_object_type(self):
        """DB object_type is NOT overwritten by name heuristic."""
        # SL-16: heuristic returns "PAYLOAD", but DB has "ROCKET BODY"
        sat = _make_satellite(name="SL-16")
        sat.to_dict = lambda: {
            "name": "SL-16",
            "norad_id": 25544,
            "omm": dict(_ISS_OMM),
            "object_type": "ROCKET BODY",
        }
        entry = MagicMock()
        entry.to_satellite.return_value = sat
        svc = _build_svc([entry])

        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 420.0),
        ):
            result = await svc.filter_orbital_objects(alt_min=300, alt_max=500)

        assert len(result) == 1
        assert result[0]["object_type"] == "ROCKET BODY"

    async def test_falls_back_to_heuristic_when_absent(self):
        """When object_type is missing from to_dict, heuristic is used."""
        sat = _make_satellite(name="COSMOS 2251 DEB")
        # to_dict without object_type (legacy data)
        entry = MagicMock()
        entry.to_satellite.return_value = sat
        svc = _build_svc([entry])

        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 420.0),
        ):
            result = await svc.filter_orbital_objects(alt_min=300, alt_max=500)

        assert len(result) == 1
        assert result[0]["object_type"] == "DEBRIS"

    async def test_fetch_and_filter_preserves_db_type(self):
        """fetch_and_filter_orbital_data also preserves DB object_type."""
        sat = _make_satellite(name="SL-16")
        sat.to_dict = lambda: {
            "name": "SL-16",
            "norad_id": 25544,
            "omm": dict(_ISS_OMM),
            "object_type": "ROCKET BODY",
        }
        entry = MagicMock()
        entry.to_satellite.return_value = sat
        svc = _build_svc([entry])

        with patch.object(
            OrbitalDataService,
            "get_satellite_position",
            return_value=(51.6, -0.1, 420.0),
        ):
            objects, _ = await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)

        assert len(objects) == 1
        assert objects[0]["object_type"] == "ROCKET BODY"


class TestFilterOrbitalObjectsLogging:
    """#534: filter_orbital_objects must log warning (not exception) when returning []."""

    async def test_logs_warning_on_service_unavailable(self, caplog):
        """ServiceUnavailableError should produce a WARNING, not an ERROR traceback."""
        import logging

        svc = _build_svc()
        svc._repo.get_by_category = AsyncMock(
            side_effect=ServiceUnavailableError("db connection lost")
        )

        with caplog.at_level(logging.WARNING, logger="backend.modules.launch_risk.orbital_data"):
            result = await svc.filter_orbital_objects(alt_min=200, alt_max=600)

        assert result == []
        warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert any("orbital_data filter returned empty" in r.message for r in warning_records)
        assert any("ServiceUnavailableError" in r.message for r in warning_records)
        # Must NOT produce ERROR-level records for this expected degradation
        error_records = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert not error_records, (
            f"Expected WARNING, not ERROR for data unavailability: {error_records}"
        )

    async def test_logs_warning_on_key_error(self, caplog):
        """KeyError should produce a WARNING with the exception type name."""
        import logging

        svc = _build_svc()
        svc._repo.get_by_category = AsyncMock(side_effect=KeyError("missing_key"))

        with caplog.at_level(logging.WARNING, logger="backend.modules.launch_risk.orbital_data"):
            result = await svc.filter_orbital_objects(alt_min=200, alt_max=600)

        assert result == []
        warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert any("KeyError" in r.message for r in warning_records)

    async def test_logs_warning_on_os_error(self, caplog):
        """OSError should produce a WARNING with the exception type name."""
        import logging

        svc = _build_svc()
        svc._repo.get_by_category = AsyncMock(side_effect=OSError("disk failure"))

        with caplog.at_level(logging.WARNING, logger="backend.modules.launch_risk.orbital_data"):
            result = await svc.filter_orbital_objects(alt_min=200, alt_max=600)

        assert result == []
        warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert any("OSError" in r.message for r in warning_records)


class TestGetTleByCategory:
    """#308: get_tle_by_category reads from local DB."""

    async def test_reads_from_repo(self):
        svc = _build_svc([_make_catalog_entry()])

        result = await svc.get_tle_by_category("stations", limit=100)

        svc._repo.get_by_category.assert_awaited_once_with("stations", limit=100, offset=0)
        assert result["category"] == "stations"
        assert result["count"] == 1

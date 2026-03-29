"""Tests for Globe3DService -- CZML generation, orbital ops, CRUD."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, NotFoundError, ServiceUnavailableError
from backend.modules.globe_3d.schemas import CameraPosition
from backend.modules.globe_3d.service import Globe3DService
from backend.shared.orbital.propagator import BatchPropagationResult

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache


# -- Helpers ------------------------------------------------------------------


_ISS_OMM = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-02-14T13:10:30",
    "MEAN_MOTION": 15.4891,
    "ECCENTRICITY": 0.0001402,
    "INCLINATION": 51.6436,
    "RA_OF_ASC_NODE": 213.5765,
    "ARG_OF_PERICENTER": 304.2495,
    "MEAN_ANOMALY": 203.4543,
    "BSTAR": 0.000030374,
    "MEAN_MOTION_DOT": 0.00001067,
    "MEAN_MOTION_DDOT": 0.0,
}


def _make_satellite(norad_id: int = 25544, name: str = "ISS"):
    """Create a mock Satellite-like object."""
    sat = MagicMock()
    sat.name = name
    sat.norad_id = norad_id
    sat.omm = dict(_ISS_OMM)
    sat.to_dict = lambda: {
        "name": name,
        "norad_id": norad_id,
        "omm": dict(_ISS_OMM),
    }
    return sat


def _make_catalog_entry(norad_id: int = 25544, name: str = "ISS"):
    """Create a mock SatelliteCatalog entry that converts to a Satellite via to_satellite()."""
    entry = MagicMock()
    entry.norad_id = norad_id
    entry.object_name = name
    entry.to_satellite.return_value = _make_satellite(norad_id, name)
    return entry


def _patch_repo(svc: Globe3DService, entries: list | None = None, *, catalog_empty: bool = False):
    """Replace service repo with a mock returning given entries.

    catalog_empty=False (default): count() returns 1000 (catalog has data, just not for this query).
    catalog_empty=True: count() returns 0 (triggers bootstrap path).
    """
    mock_repo = MagicMock()
    mock_repo.get_by_category = AsyncMock(return_value=entries or [])
    mock_repo.get_by_norad_ids = AsyncMock(return_value=entries or [])
    mock_repo.count = AsyncMock(return_value=0 if catalog_empty else 1000)
    svc._repo = mock_repo
    return mock_repo


def _camera() -> CameraPosition:
    return CameraPosition(longitude=2.35, latitude=48.86, height=10_000_000)


def _make_batch_result(
    n_sats: int = 1,
    lat: float = 10.0,
    lon: float = 20.0,
    alt_km: float = 408.0,
    n_steps: int = 1,
) -> BatchPropagationResult:
    """Create a mock BatchPropagationResult for testing."""
    return BatchPropagationResult(
        lats=np.full((n_sats, n_steps), lat),
        lons=np.full((n_sats, n_steps), lon),
        alts_km=np.full((n_sats, n_steps), alt_km),
        times_iso=[f"2026-01-01T00:0{i}:00" for i in range(n_steps)],
        valid_mask=np.ones((n_sats, n_steps), dtype=bool),
        norad_ids=[25544 + i for i in range(n_sats)],
    )


def _make_batch_result_all_failed(n_sats: int = 1, n_steps: int = 1) -> BatchPropagationResult:
    """Create a BatchPropagationResult where all steps have errors."""
    return BatchPropagationResult(
        lats=np.zeros((n_sats, n_steps)),
        lons=np.zeros((n_sats, n_steps)),
        alts_km=np.zeros((n_sats, n_steps)),
        times_iso=[f"2026-01-01T00:0{i}:00" for i in range(n_steps)],
        valid_mask=np.zeros((n_sats, n_steps), dtype=bool),
        norad_ids=[25544 + i for i in range(n_sats)],
    )


# -- CZML / Orbital -----------------------------------------------------------


class TestGenerateCZML:
    """CZML generation via shared orbital utilities."""

    async def test_generate_czml_by_norad_ids(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry()]
        _patch_repo(svc, entries)

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=1),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[25544])

        assert resp.object_count == 1
        assert len(resp.czml) == 2

    async def test_generate_czml_by_category(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(25544, "ISS"), _make_catalog_entry(48274, "CSS")]
        _patch_repo(svc, entries)

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=2),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}, {"id": "sat_48274"}],
            ),
        ):
            resp = await svc.generate_czml(category="stations")

        assert resp.object_count == 2

    async def test_generate_czml_serves_precomputed_cache(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """#308: category request with pre-computed CZML in Redis returns instantly."""
        svc = Globe3DService(db=test_session, cache=cache)
        precomputed_czml = [{"id": "document"}, {"id": "sat_25544"}, {"id": "sat_48274"}]

        # Prime the pre-computed cache
        await cache.set(
            "czml_precomputed", "stations", {"czml": precomputed_czml, "object_count": 2}, ttl=7200
        )

        resp = await svc.generate_czml(category="stations")

        assert resp.object_count == 2
        assert resp.czml == precomputed_czml

    async def test_generate_czml_cache_miss_falls_through_to_db(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """#308: if pre-computed CZML cache misses, falls back to DB + propagation."""
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(25544, "ISS")]
        _patch_repo(svc, entries)

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=1),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}],
            ),
        ):
            resp = await svc.generate_czml(category="stations")

        assert resp.object_count == 1
        svc._repo.get_by_category.assert_awaited_once()

    async def test_generate_czml_correct_object_count(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(i, f"SAT-{i}") for i in range(5)]
        _patch_repo(svc, entries)

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=5),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}] + [{"id": f"sat_{i}"} for i in range(5)],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[0, 1, 2, 3, 4])

        assert resp.object_count == 5

    async def test_generate_czml_respects_max_objects(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """max_objects truncates the satellite list before propagation (regression #116)."""
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(i, f"SAT-{i}") for i in range(10)]
        _patch_repo(svc, entries)

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=3),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}] + [{"id": f"sat_{i}"} for i in range(3)],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=list(range(10)), max_objects=3)

        assert resp.object_count == 3

    async def test_generate_czml_empty_catalog_returns_document(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [])

        resp = await svc.generate_czml(norad_ids=[99999])

        assert resp.object_count == 0
        assert len(resp.czml) >= 1  # at least the document packet

    async def test_regression_F289_propagate_satellites_extracted(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """F-289: _propagate_satellites builds cartographic arrays independently."""
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with patch(
            "backend.modules.globe_3d.orbital_service.propagate_batch",
            return_value=_make_batch_result(n_sats=1, lat=10.0, lon=20.0, alt_km=408.0),
        ):
            result, failed_count = await svc._propagate_satellites(
                [sat], hours_ahead=2, step_minutes=1
            )

        assert len(result) == 1
        assert failed_count == 0
        assert "trajectory" in result[0]
        assert result[0]["trajectory"] == [0.0, 20.0, 10.0, 408000.0]


class TestTryServeFromCache:
    """_try_serve_from_cache returns pre-computed CZML or None."""

    async def test_returns_cached_response_for_category_only(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        precomputed = [{"id": "document"}, {"id": "sat_25544"}]
        await cache.set(
            "czml_precomputed", "stations", {"czml": precomputed, "object_count": 2}, ttl=3600
        )

        result = await svc._try_serve_from_cache(
            category="stations",
            norad_ids=None,
            object_type=None,
            altitude_min=None,
            altitude_max=None,
            max_objects=500,
        )

        assert result is not None
        assert result.object_count == 2
        assert result.czml == precomputed

    async def test_returns_none_when_norad_ids_present(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)

        result = await svc._try_serve_from_cache(
            category="stations",
            norad_ids=[25544],
            object_type=None,
            altitude_min=None,
            altitude_max=None,
            max_objects=500,
        )

        assert result is None

    async def test_returns_none_when_filters_present(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)

        result = await svc._try_serve_from_cache(
            category="stations",
            norad_ids=None,
            object_type="PAYLOAD",
            altitude_min=None,
            altitude_max=None,
            max_objects=500,
        )

        assert result is None

    async def test_returns_none_when_cache_miss(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)

        result = await svc._try_serve_from_cache(
            category="unknown",
            norad_ids=None,
            object_type=None,
            altitude_min=None,
            altitude_max=None,
            max_objects=500,
        )

        assert result is None

    async def test_truncates_czml_when_count_exceeds_max_objects(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """GH-547: when cached count > max_objects, truncate CZML instead of returning None."""
        svc = Globe3DService(db=test_session, cache=cache)
        # Build a cache with 5 entity packets + 1 document header
        cached_czml = [{"id": "document"}] + [{"id": f"sat_{i}"} for i in range(5)]
        await cache.set(
            "czml_precomputed",
            "stations",
            {"czml": cached_czml, "object_count": 5},
            ttl=3600,
        )

        result = await svc._try_serve_from_cache(
            category="stations",
            norad_ids=None,
            object_type=None,
            altitude_min=None,
            altitude_max=None,
            max_objects=3,
        )

        assert result is not None
        assert result.object_count == 3
        # Document header + 3 entity packets
        assert len(result.czml) == 4
        assert result.czml[0] == {"id": "document"}

    async def test_truncation_preserves_document_header(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """GH-547: truncation keeps czml[0] (document) + czml[1:max_objects+1]."""
        svc = Globe3DService(db=test_session, cache=cache)
        cached_czml = [{"id": "document", "name": "Satellites", "version": "1.0"}] + [
            {"id": f"sat_{i}", "name": f"SAT-{i}"} for i in range(10)
        ]
        await cache.set(
            "czml_precomputed",
            "debris",
            {"czml": cached_czml, "object_count": 10},
            ttl=3600,
        )

        result = await svc._try_serve_from_cache(
            category="debris",
            norad_ids=None,
            object_type=None,
            altitude_min=None,
            altitude_max=None,
            max_objects=2,
        )

        assert result is not None
        assert result.object_count == 2
        assert result.czml[0]["id"] == "document"
        assert result.czml[1]["id"] == "sat_0"
        assert result.czml[2]["id"] == "sat_1"
        assert len(result.czml) == 3


class TestApplyFilters:
    """_apply_filters chains object_type, altitude, and max_objects filters."""

    def test_filters_by_object_type(self):
        sats = [_make_satellite(1, "SAT-1"), _make_satellite(2, "SAT-2")]
        sats[0].omm["OBJECT_TYPE"] = "PAYLOAD"
        sats[1].omm["OBJECT_TYPE"] = "DEBRIS"

        result = Globe3DService._apply_filters(
            sats, object_type="DEBRIS", altitude_min=None, altitude_max=None, max_objects=500
        )

        assert len(result) == 1
        assert result[0].norad_id == 2

    def test_caps_at_max_objects(self):
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(10)]

        result = Globe3DService._apply_filters(
            sats, object_type=None, altitude_min=None, altitude_max=None, max_objects=3
        )

        assert len(result) == 3

    def test_no_filters_returns_all(self):
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(5)]

        result = Globe3DService._apply_filters(
            sats, object_type=None, altitude_min=None, altitude_max=None, max_objects=500
        )

        assert len(result) == 5

    def test_combined_type_and_max(self):
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(10)]
        for s in sats:
            s.omm["OBJECT_TYPE"] = "PAYLOAD"

        result = Globe3DService._apply_filters(
            sats, object_type="PAYLOAD", altitude_min=None, altitude_max=None, max_objects=3
        )

        assert len(result) == 3

    def test_gh473_debris_with_nonstandard_name_uses_omm_type(self):
        """GH-473: debris satellite with non-standard name must use omm OBJECT_TYPE, not heuristic."""
        sat = _make_satellite(99999, "SL-16")  # no " DEB" in name
        sat.omm["OBJECT_TYPE"] = "DEBRIS"

        result = Globe3DService._apply_filters(
            [sat], object_type="DEBRIS", altitude_min=None, altitude_max=None, max_objects=500
        )

        # Before fix: heuristic detect_object_type("SL-16") returns "PAYLOAD" -> filtered out
        # After fix: omm["OBJECT_TYPE"] = "DEBRIS" -> kept
        assert len(result) == 1
        assert result[0].norad_id == 99999


class TestFetchSatellitesFromDB:
    """#308: _fetch_satellites reads from local PostgreSQL catalog."""

    async def test_fetch_by_category_uses_repo(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(25544, "ISS")]
        mock_repo = _patch_repo(svc, entries)

        result = await svc._fetch_satellites(category="stations")

        assert len(result) == 1
        assert result[0].norad_id == 25544
        mock_repo.get_by_category.assert_awaited_once_with("stations", limit=10_000)

    async def test_fetch_by_norad_ids_uses_repo(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(25544, "ISS")]
        mock_repo = _patch_repo(svc, entries)

        result = await svc._fetch_satellites(norad_ids=[25544])

        assert len(result) == 1
        mock_repo.get_by_norad_ids.assert_awaited_once_with([25544])

    async def test_fetch_empty_returns_empty(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)

        result = await svc._fetch_satellites()
        assert result == []


class TestSilentErrorHandling:
    """#168: Globe 3D must not silently swallow errors."""

    async def test_altitude_filter_logs_warning(
        self, test_session: AsyncSession, cache: RedisCache, caplog
    ) -> None:
        """Altitude filter exceptions must log at WARNING, not DEBUG."""
        import logging

        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.get_orbit_info",
                side_effect=ValueError("bad TLE"),
            ),
            caplog.at_level(logging.WARNING, logger="backend.modules.globe_3d.orbital_service"),
        ):
            result = svc._apply_altitude_filter([sat], altitude_min=200, altitude_max=600)

        assert result == []
        assert any("Altitude filter failed" in r.message for r in caplog.records)

    async def test_propagation_all_fail_raises(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """If all propagations fail, _propagate_satellites raises ServiceUnavailableError."""
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(3)]

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result_all_failed(n_sats=3),
            ),
            pytest.raises(ServiceUnavailableError, match="All satellite propagations failed"),
        ):
            await svc._propagate_satellites(sats, hours_ahead=2, step_minutes=1)

    async def test_propagation_all_fail_logs_error(
        self, test_session: AsyncSession, cache: RedisCache, caplog
    ) -> None:
        """When all propagations fail, an ERROR is logged before raising."""
        import logging

        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(3)]

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result_all_failed(n_sats=3),
            ),
            caplog.at_level(logging.ERROR, logger="backend.modules.globe_3d.orbital_service"),
            pytest.raises(ServiceUnavailableError),
        ):
            await svc._propagate_satellites(sats, hours_ahead=2, step_minutes=1)

        assert any(
            "All 3 satellite propagations failed" in r.message
            for r in caplog.records
            if r.levelno == logging.ERROR
        )

    async def test_propagation_partial_fail_returns_count(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """_propagate_satellites returns the count of failed satellites."""
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(3)]

        # 2 of 3 fail: valid_mask has first sat valid, rest invalid
        result = _make_batch_result(n_sats=3)
        result.valid_mask[1, :] = False
        result.valid_mask[2, :] = False

        with patch(
            "backend.modules.globe_3d.orbital_service.propagate_batch",
            return_value=result,
        ):
            sat_dicts, failed_count = await svc._propagate_satellites(
                sats, hours_ahead=2, step_minutes=1
            )

        assert failed_count == 2
        assert len(sat_dicts) == 1

    async def test_propagation_majority_fail_logs_warning(
        self, test_session: AsyncSession, cache: RedisCache, caplog
    ) -> None:
        """When >50% of propagations fail, a WARNING is logged."""
        import logging

        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(4)]

        # 3 of 4 fail
        result = _make_batch_result(n_sats=4)
        result.valid_mask[1, :] = False
        result.valid_mask[2, :] = False
        result.valid_mask[3, :] = False

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=result,
            ),
            caplog.at_level(logging.WARNING, logger="backend.modules.globe_3d.orbital_service"),
        ):
            await svc._propagate_satellites(sats, hours_ahead=2, step_minutes=1)

        assert any(
            "3/4 satellite propagations failed" in r.message
            for r in caplog.records
            if r.levelno == logging.WARNING
        )

    async def test_generate_czml_propagation_failure_returns_empty(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """generate_czml catches propagation failure and returns empty CZML with warnings."""
        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [_make_catalog_entry()])

        with patch(
            "backend.modules.globe_3d.orbital_service.propagate_batch",
            return_value=_make_batch_result_all_failed(n_sats=1),
        ):
            resp = await svc.generate_czml(norad_ids=[25544])

        assert resp.object_count == 0
        assert len(resp.czml) >= 1
        assert resp.czml[0]["id"] == "document"
        assert len(resp.warnings) == 1
        assert "1/1 satellites failed propagation" in resp.warnings[0]

    async def test_generate_czml_partial_failure_populates_warnings(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """generate_czml populates warnings when some propagations fail."""
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry(i, f"SAT-{i}") for i in range(3)]
        _patch_repo(svc, entries)

        # 1 of 3 fails
        result = _make_batch_result(n_sats=3)
        result.valid_mask[2, :] = False

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=result,
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_0"}, {"id": "sat_1"}],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[0, 1, 2])

        assert resp.object_count == 2
        assert len(resp.warnings) == 1
        assert "1/3 satellites failed propagation" in resp.warnings[0]

    async def test_generate_czml_no_failure_no_warnings(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """generate_czml returns empty warnings when all propagations succeed."""
        svc = Globe3DService(db=test_session, cache=cache)
        entries = [_make_catalog_entry()]
        _patch_repo(svc, entries)

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=1),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[25544])

        assert resp.warnings == []


class TestGetGroundTrack:
    async def test_ground_track_returns_points(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [_make_catalog_entry()])

        with patch(
            "backend.modules.globe_3d.orbital_service.propagate_orbit",
            new_callable=AsyncMock,
            return_value=[
                {
                    "time": "2026-01-01T00:00:00",
                    "lat": 10.0,
                    "lon": 20.0,
                    "alt_km": 408.0,
                    "velocity_km_s": 7.66,
                },
                {
                    "time": "2026-01-01T00:01:00",
                    "lat": 10.5,
                    "lon": 20.5,
                    "alt_km": 408.1,
                    "velocity_km_s": 7.66,
                },
            ],
        ):
            resp = await svc.get_ground_track(25544)

        assert resp.norad_id == 25544
        assert len(resp.points) == 2
        assert resp.points[0].lat == 10.0

    async def test_ground_track_not_found(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [])

        with pytest.raises(Exception, match="not found"):
            await svc.get_ground_track(99999)


class TestCheckVisibility:
    async def test_visibility_returns_result(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [_make_catalog_entry()])

        with patch(
            "backend.modules.globe_3d.orbital_service.check_visibility",
            new_callable=AsyncMock,
            return_value={
                "altitude_deg": 45.2,
                "azimuth_deg": 135.6,
                "distance_km": 450.2,
                "is_visible": True,
            },
        ):
            resp = await svc.check_satellite_visibility(
                25544, observer_lat=48.86, observer_lon=2.35
            )

        assert resp.is_visible is True
        assert resp.altitude_deg == 45.2

    async def test_regression_F144_sgp4_error_raises_service_unavailable(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        """F-144: check_satellite_visibility must handle SGP4 error dict."""
        from backend.core.exceptions import ServiceUnavailableError

        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [_make_catalog_entry()])

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.check_visibility",
                new_callable=AsyncMock,
                return_value={"error": "SGP4 error code 6"},
            ),
            pytest.raises(ServiceUnavailableError, match="SGP4 propagation failed"),
        ):
            await svc.check_satellite_visibility(25544, observer_lat=48.86, observer_lon=2.35)


class TestGetOrbitalInfo:
    async def test_orbital_info_returns_params(
        self, test_session: AsyncSession, cache: RedisCache
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        _patch_repo(svc, [_make_catalog_entry()])

        with patch(
            "backend.modules.globe_3d.orbital_service.get_orbit_info",
            return_value={
                "inclination_deg": 51.64,
                "eccentricity": 0.0001402,
                "period_minutes": 92.87,
                "altitude_km_approx": 408.0,
                "orbit_type": "LEO",
                "raan_deg": 213.58,
                "arg_perigee_deg": 304.25,
                "mean_motion_rev_day": 15.49,
            },
        ):
            resp = await svc.get_orbital_info(25544)

        assert resp.orbit_type == "LEO"
        assert resp.norad_id == 25544


# -- CRUD SavedViews ----------------------------------------------------------


class TestSavedViewsCRUD:
    async def test_create_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        data = SavedViewCreate(name="My View", camera_position=_camera())
        view = await svc.create_view(test_user.id, data)

        assert view.name == "My View"
        assert view.id is not None

    async def test_list_views(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        await svc.create_view(test_user.id, SavedViewCreate(name="V1", camera_position=_camera()))
        await svc.create_view(test_user.id, SavedViewCreate(name="V2", camera_position=_camera()))

        views = await svc.list_views(test_user.id)
        assert len(views) == 2

    async def test_get_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        created = await svc.create_view(
            test_user.id, SavedViewCreate(name="Get", camera_position=_camera())
        )
        view = await svc.get_view(test_user.id, created.id)
        assert view.name == "Get"

    async def test_get_view_wrong_user(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        created = await svc.create_view(
            test_user.id, SavedViewCreate(name="Private", camera_position=_camera())
        )
        other_user_id = uuid.uuid4()

        with pytest.raises((NotFoundError, ConflictError)):
            await svc.get_view(other_user_id, created.id)

    async def test_update_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate, SavedViewUpdate

        created = await svc.create_view(
            test_user.id, SavedViewCreate(name="Old", camera_position=_camera())
        )
        updated = await svc.update_view(test_user.id, created.id, SavedViewUpdate(name="New"))
        assert updated.name == "New"

    async def test_delete_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        created = await svc.create_view(
            test_user.id, SavedViewCreate(name="Del", camera_position=_camera())
        )
        await svc.delete_view(test_user.id, created.id)

        with pytest.raises((NotFoundError, ConflictError)):
            await svc.get_view(test_user.id, created.id)

    async def test_create_duplicate_name_raises(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        await svc.create_view(test_user.id, SavedViewCreate(name="Dup", camera_position=_camera()))
        with pytest.raises((NotFoundError, ConflictError)):
            await svc.create_view(
                test_user.id, SavedViewCreate(name="Dup", camera_position=_camera())
            )

    async def test_set_default_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate, SavedViewUpdate

        v1 = await svc.create_view(
            test_user.id, SavedViewCreate(name="V1", camera_position=_camera())
        )
        v2 = await svc.create_view(
            test_user.id, SavedViewCreate(name="V2", camera_position=_camera())
        )

        await svc.update_view(test_user.id, v1.id, SavedViewUpdate(is_default=True))
        await svc.update_view(test_user.id, v2.id, SavedViewUpdate(is_default=True))

        # v1 should no longer be default
        refreshed_v1 = await svc.get_view(test_user.id, v1.id)
        refreshed_v2 = await svc.get_view(test_user.id, v2.id)
        assert refreshed_v1.is_default is False
        assert refreshed_v2.is_default is True


# -- CRUD TrackedObjects ------------------------------------------------------


class TestTrackedObjectsCRUD:
    async def test_track_object(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        obj = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        assert obj.norad_id == 25544

    async def test_list_tracked(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=48274))

        tracked = await svc.list_tracked(test_user.id)
        assert len(tracked) == 2

    async def test_update_tracked(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate, TrackedObjectUpdate

        created = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        updated = await svc.update_tracked(
            test_user.id, created.id, TrackedObjectUpdate(custom_label="ISS")
        )
        assert updated.custom_label == "ISS"

    async def test_untrack_object(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        created = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        await svc.untrack_object(test_user.id, created.id)

        tracked = await svc.list_tracked(test_user.id)
        assert len(tracked) == 0

    async def test_track_duplicate_norad_raises(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        with pytest.raises((NotFoundError, ConflictError)):
            await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))

    async def test_get_tracked_czml(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        _patch_repo(svc, [_make_catalog_entry()])

        with (
            patch(
                "backend.modules.globe_3d.orbital_service.propagate_batch",
                return_value=_make_batch_result(n_sats=1),
            ),
            patch(
                "backend.modules.globe_3d.orbital_service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}],
            ),
        ):
            resp = await svc.get_tracked_czml(test_user.id)

        assert resp.object_count >= 1

    async def test_track_invalid_norad_raises_not_found(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        """GH-419: tracking an unknown NORAD ID raises NotFoundError when catalog is populated."""
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        with (
            patch(
                "backend.shared.data_sources.satellite_repository.SatelliteRepository.exists_by_norad_id",
                new_callable=AsyncMock,
                return_value=False,
            ),
            patch(
                "backend.shared.data_sources.satellite_repository.SatelliteRepository.count",
                new_callable=AsyncMock,
                return_value=1000,
            ),
            pytest.raises(NotFoundError, match="NORAD ID 99999"),
        ):
            await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=99999))

    async def test_track_unknown_norad_passes_when_catalog_empty(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        """GH-419: tracking an unknown NORAD ID is allowed when catalog is empty (bootstrap)."""
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        with (
            patch(
                "backend.shared.data_sources.satellite_repository.SatelliteRepository.exists_by_norad_id",
                new_callable=AsyncMock,
                return_value=False,
            ),
            patch(
                "backend.shared.data_sources.satellite_repository.SatelliteRepository.count",
                new_callable=AsyncMock,
                return_value=0,
            ),
        ):
            obj = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=99999))
            assert obj.norad_id == 99999


# -- Regression: ISSUE-24-A race condition -----------------------------------


class TestRegressionISSUE24A:
    """ISSUE-24-A: IntegrityError on concurrent insert handled gracefully."""

    async def test_create_view_integrity_error_raises_conflict(
        self, cache: RedisCache, test_user: User
    ) -> None:
        """If a concurrent insert causes IntegrityError on create_view,
        the service re-SELECTs and raises ConflictError (not IntegrityError)."""
        from unittest.mock import AsyncMock as _AsyncMock
        from unittest.mock import MagicMock as _MagicMock

        from backend.modules.globe_3d.models import SavedView
        from backend.modules.globe_3d.schemas import SavedViewCreate

        mock_db = _AsyncMock()
        # First execute (duplicate check) returns nothing, second (re-SELECT) returns existing
        existing_view = _MagicMock(spec=SavedView)
        existing_view.name = "Race"

        mock_result_empty = _MagicMock()
        mock_result_empty.scalar_one_or_none.return_value = None

        mock_result_existing = _MagicMock()
        mock_result_existing.scalar_one_or_none.return_value = existing_view

        mock_db.execute = _AsyncMock(side_effect=[mock_result_empty, mock_result_existing])
        mock_db.add = _MagicMock()
        mock_db.commit = _AsyncMock(
            side_effect=IntegrityError(None, None, Exception("unique violation"))
        )
        mock_db.rollback = _AsyncMock()

        svc = Globe3DService(db=mock_db, cache=cache)
        with pytest.raises(ConflictError):
            await svc.create_view(
                test_user.id, SavedViewCreate(name="Race", camera_position=_camera())
            )

        mock_db.rollback.assert_called_once()

    async def test_track_object_integrity_error_raises_conflict(
        self, cache: RedisCache, test_user: User
    ) -> None:
        """If a concurrent insert causes IntegrityError on track_object,
        the service re-SELECTs and raises ConflictError (not IntegrityError)."""
        from unittest.mock import AsyncMock as _AsyncMock
        from unittest.mock import MagicMock as _MagicMock

        from backend.modules.globe_3d.models import TrackedObject
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        mock_db = _AsyncMock()
        existing_obj = _MagicMock(spec=TrackedObject)
        existing_obj.norad_id = 99001

        mock_result_empty = _MagicMock()
        mock_result_empty.scalar_one_or_none.return_value = None

        mock_result_existing = _MagicMock()
        mock_result_existing.scalar_one_or_none.return_value = existing_obj

        mock_db.execute = _AsyncMock(side_effect=[mock_result_empty, mock_result_existing])
        mock_db.add = _MagicMock()
        mock_db.commit = _AsyncMock(
            side_effect=IntegrityError(None, None, Exception("unique violation"))
        )
        mock_db.rollback = _AsyncMock()

        svc = Globe3DService(db=mock_db, cache=cache)
        with pytest.raises(ConflictError):
            await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=99001))

        mock_db.rollback.assert_called_once()


# -- Regression: ISSUE-24-C pagination list_views / list_tracked -------------


class TestRegressionISSUE24C:
    """ISSUE-24-C: list_views and list_tracked accept limit/offset params."""

    async def test_regression_ISSUE24C_list_views_pagination(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        """list_views must respect limit/offset parameters."""
        from backend.modules.globe_3d.schemas import SavedViewCreate

        svc = Globe3DService(db=test_session, cache=cache)
        for i in range(5):
            await svc.create_view(
                test_user.id, SavedViewCreate(name=f"View{i}", camera_position=_camera())
            )

        page1 = await svc.list_views(test_user.id, limit=2, offset=0)
        page2 = await svc.list_views(test_user.id, limit=2, offset=2)
        all_views = await svc.list_views(test_user.id, limit=100, offset=0)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(all_views) == 5

    async def test_regression_ISSUE24C_list_tracked_pagination(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ) -> None:
        """list_tracked must respect limit/offset parameters."""
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        svc = Globe3DService(db=test_session, cache=cache)
        for norad_id in [10001, 10002, 10003, 10004, 10005]:
            await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=norad_id))

        page1 = await svc.list_tracked(test_user.id, limit=2, offset=0)
        page2 = await svc.list_tracked(test_user.id, limit=2, offset=2)
        all_tracked = await svc.list_tracked(test_user.id, limit=100, offset=0)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(all_tracked) == 5

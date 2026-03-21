"""Tests for Globe3DService -- CZML generation, orbital ops, CRUD."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, NotFoundError, ServiceUnavailableError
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


def _camera() -> dict:
    return {"longitude": 2.35, "latitude": 48.86, "height": 10_000_000}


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

    async def test_generate_czml_by_norad_ids(self, test_session: AsyncSession, cache: RedisCache):
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result(n_sats=1),
            ),
            patch(
                "backend.modules.globe_3d.service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[25544])

        assert resp.object_count == 1
        assert len(resp.czml) == 2

    async def test_generate_czml_by_category(self, test_session: AsyncSession, cache: RedisCache):
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(25544, "ISS"), _make_satellite(48274, "CSS")]

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=sats,
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result(n_sats=2),
            ),
            patch(
                "backend.modules.globe_3d.service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}, {"id": "sat_48274"}],
            ),
        ):
            resp = await svc.generate_czml(category="stations")

        assert resp.object_count == 2

    async def test_generate_czml_correct_object_count(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(5)]

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=sats,
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result(n_sats=5),
            ),
            patch(
                "backend.modules.globe_3d.service.generate_czml",
                return_value=[{"id": "document"}] + [{"id": f"sat_{i}"} for i in range(5)],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[0, 1, 2, 3, 4])

        assert resp.object_count == 5

    async def test_generate_czml_respects_max_objects(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """max_objects truncates the satellite list before propagation (regression #116)."""
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(10)]

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=sats,
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result(n_sats=3),
            ),
            patch(
                "backend.modules.globe_3d.service.generate_czml",
                return_value=[{"id": "document"}] + [{"id": f"sat_{i}"} for i in range(3)],
            ),
        ):
            resp = await svc.generate_czml(norad_ids=list(range(10)), max_objects=3)

        assert resp.object_count == 3

    async def test_generate_czml_tle_not_found_skips(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        svc = Globe3DService(db=test_session, cache=cache)

        with patch(
            "backend.modules.globe_3d.service.fetch_satellites",
            new_callable=AsyncMock,
            return_value=[],
        ):
            resp = await svc.generate_czml(norad_ids=[99999])

        assert resp.object_count == 0
        assert len(resp.czml) >= 1  # at least the document packet

    async def test_regression_F289_propagate_satellites_extracted(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """F-289: _propagate_satellites builds cartographic arrays independently."""
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with patch(
            "backend.modules.globe_3d.service.propagate_batch",
            return_value=_make_batch_result(n_sats=1, lat=10.0, lon=20.0, alt_km=408.0),
        ):
            result = await svc._propagate_satellites([sat], hours_ahead=2, step_minutes=1)

        assert len(result) == 1
        assert "trajectory" in result[0]
        assert result[0]["trajectory"] == [0.0, 20.0, 10.0, 408000.0]


class TestSourceField:
    """#167: source field must route to the correct data source."""

    async def test_source_celestrak_uses_fetch_satellites(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """source='celestrak' (default) uses fetch_satellites."""
        svc = Globe3DService(db=test_session, cache=cache)

        with patch(
            "backend.modules.globe_3d.service.fetch_satellites",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_fetch:
            await svc._fetch_satellites(category="stations", source="celestrak")

        mock_fetch.assert_awaited_once()

    async def test_source_spacetrack_uses_client(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """source='spacetrack' uses SpaceTrackClient."""
        svc = Globe3DService(db=test_session, cache=cache)

        mock_client = MagicMock()
        mock_client.is_configured.return_value = True
        mock_client.fetch_all_objects = AsyncMock(return_value=[])
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch(
            "backend.modules.globe_3d.service.SpaceTrackClient",
            return_value=mock_client,
        ):
            result = await svc._fetch_satellites(source="spacetrack")

        assert result == []
        mock_client.fetch_all_objects.assert_awaited_once()

    async def test_source_spacetrack_not_configured_raises(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """SpaceTrack not configured -> ServiceUnavailableError."""
        svc = Globe3DService(db=test_session, cache=cache)

        mock_client = MagicMock()
        mock_client.is_configured.return_value = False
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with (
            patch(
                "backend.modules.globe_3d.service.SpaceTrackClient",
                return_value=mock_client,
            ),
            pytest.raises(ServiceUnavailableError, match="SpaceTrack API not configured"),
        ):
            await svc._fetch_satellites(source="spacetrack")


class TestSilentErrorHandling:
    """#168: Globe 3D must not silently swallow errors."""

    async def test_altitude_filter_logs_warning(
        self, test_session: AsyncSession, cache: RedisCache, caplog
    ):
        """Altitude filter exceptions must log at WARNING, not DEBUG."""
        import logging

        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.get_orbit_info",
                side_effect=ValueError("bad TLE"),
            ),
            caplog.at_level(logging.WARNING, logger="backend.modules.globe_3d.service"),
        ):
            result = svc._apply_altitude_filter([sat], altitude_min=200, altitude_max=600)

        assert result == []
        assert any("Altitude filter failed" in r.message for r in caplog.records)

    async def test_propagation_all_fail_raises(self, test_session: AsyncSession, cache: RedisCache):
        """If all propagations fail, _propagate_satellites raises ServiceUnavailableError."""
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite(i, f"SAT-{i}") for i in range(3)]

        with (
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result_all_failed(n_sats=3),
            ),
            pytest.raises(ServiceUnavailableError, match="All satellite propagations failed"),
        ):
            await svc._propagate_satellites(sats, hours_ahead=2, step_minutes=1)

    async def test_generate_czml_propagation_failure_returns_empty(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """generate_czml catches propagation failure and returns empty CZML document."""
        svc = Globe3DService(db=test_session, cache=cache)
        sats = [_make_satellite()]

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=sats,
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result_all_failed(n_sats=1),
            ),
        ):
            resp = await svc.generate_czml(norad_ids=[25544])

        assert resp.object_count == 0
        assert len(resp.czml) >= 1
        assert resp.czml[0]["id"] == "document"


class TestGetGroundTrack:
    async def test_ground_track_returns_points(self, test_session: AsyncSession, cache: RedisCache):
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_orbit",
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
            ),
        ):
            resp = await svc.get_ground_track(25544)

        assert resp.norad_id == 25544
        assert len(resp.points) == 2
        assert resp.points[0].lat == 10.0

    async def test_ground_track_tle_not_found(self, test_session: AsyncSession, cache: RedisCache):
        svc = Globe3DService(db=test_session, cache=cache)

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[],
            ),
            pytest.raises(Exception, match="not found"),
        ):
            await svc.get_ground_track(99999)


class TestCheckVisibility:
    async def test_visibility_returns_result(self, test_session: AsyncSession, cache: RedisCache):
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ),
            patch(
                "backend.modules.globe_3d.service.check_visibility",
                new_callable=AsyncMock,
                return_value={
                    "altitude_deg": 45.2,
                    "azimuth_deg": 135.6,
                    "distance_km": 450.2,
                    "is_visible": True,
                },
            ),
        ):
            resp = await svc.check_satellite_visibility(
                25544, observer_lat=48.86, observer_lon=2.35
            )

        assert resp.is_visible is True
        assert resp.altitude_deg == 45.2

    async def test_regression_F144_sgp4_error_raises_service_unavailable(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """F-144: check_satellite_visibility must handle SGP4 error dict
        instead of crashing with KeyError."""
        from backend.core.exceptions import ServiceUnavailableError

        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ),
            patch(
                "backend.modules.globe_3d.service.check_visibility",
                new_callable=AsyncMock,
                return_value={"error": "SGP4 error code 6"},
            ),
            pytest.raises(ServiceUnavailableError, match="SGP4 propagation failed"),
        ):
            await svc.check_satellite_visibility(25544, observer_lat=48.86, observer_lon=2.35)


class TestGetOrbitalInfo:
    async def test_orbital_info_returns_params(self, test_session: AsyncSession, cache: RedisCache):
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ),
            patch(
                "backend.modules.globe_3d.service.get_orbit_info",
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
            ),
        ):
            resp = await svc.get_orbital_info(25544)

        assert resp.orbit_type == "LEO"
        assert resp.norad_id == 25544


# -- CRUD SavedViews ----------------------------------------------------------


class TestSavedViewsCRUD:
    async def test_create_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        data = SavedViewCreate(name="My View", camera_position=_camera())
        view = await svc.create_view(test_user.id, data)

        assert view.name == "My View"
        assert view.id is not None

    async def test_list_views(self, test_session: AsyncSession, cache: RedisCache, test_user: User):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        await svc.create_view(test_user.id, SavedViewCreate(name="V1", camera_position=_camera()))
        await svc.create_view(test_user.id, SavedViewCreate(name="V2", camera_position=_camera()))

        views = await svc.list_views(test_user.id)
        assert len(views) == 2

    async def test_get_view(self, test_session: AsyncSession, cache: RedisCache, test_user: User):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        created = await svc.create_view(
            test_user.id, SavedViewCreate(name="Get", camera_position=_camera())
        )
        view = await svc.get_view(test_user.id, created.id)
        assert view.name == "Get"

    async def test_get_view_wrong_user(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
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
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate, SavedViewUpdate

        created = await svc.create_view(
            test_user.id, SavedViewCreate(name="Old", camera_position=_camera())
        )
        updated = await svc.update_view(test_user.id, created.id, SavedViewUpdate(name="New"))
        assert updated.name == "New"

    async def test_delete_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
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
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import SavedViewCreate

        await svc.create_view(test_user.id, SavedViewCreate(name="Dup", camera_position=_camera()))
        with pytest.raises((NotFoundError, ConflictError)):
            await svc.create_view(
                test_user.id, SavedViewCreate(name="Dup", camera_position=_camera())
            )

    async def test_set_default_view(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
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
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        obj = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        assert obj.norad_id == 25544

    async def test_list_tracked(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=48274))

        tracked = await svc.list_tracked(test_user.id)
        assert len(tracked) == 2

    async def test_update_tracked(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate, TrackedObjectUpdate

        created = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        updated = await svc.update_tracked(
            test_user.id, created.id, TrackedObjectUpdate(custom_label="ISS")
        )
        assert updated.custom_label == "ISS"

    async def test_untrack_object(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        created = await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        await svc.untrack_object(test_user.id, created.id)

        tracked = await svc.list_tracked(test_user.id)
        assert len(tracked) == 0

    async def test_track_duplicate_norad_raises(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        with pytest.raises((NotFoundError, ConflictError)):
            await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))

    async def test_get_tracked_czml(
        self, test_session: AsyncSession, cache: RedisCache, test_user: User
    ):
        svc = Globe3DService(db=test_session, cache=cache)
        from backend.modules.globe_3d.schemas import TrackedObjectCreate

        await svc.track_object(test_user.id, TrackedObjectCreate(norad_id=25544))
        sat = _make_satellite()

        with (
            patch(
                "backend.modules.globe_3d.service.fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ),
            patch(
                "backend.modules.globe_3d.service.propagate_batch",
                return_value=_make_batch_result(n_sats=1),
            ),
            patch(
                "backend.modules.globe_3d.service.generate_czml",
                return_value=[{"id": "document"}, {"id": "sat_25544"}],
            ),
        ):
            resp = await svc.get_tracked_czml(test_user.id)

        assert resp.object_count >= 1


# -- Regression: ISSUE-24-A race condition -----------------------------------


class TestRegressionISSUE24A:
    """ISSUE-24-A: IntegrityError on concurrent insert handled gracefully."""

    async def test_create_view_integrity_error_raises_conflict(
        self, cache: RedisCache, test_user: User
    ):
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
    ):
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
    ):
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
    ):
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


# -- #174: source param propagation in secondary endpoints --------------------


class TestSourceParamPropagation:
    """#174: source param propagated to _fetch_satellites in all endpoints."""

    async def test_ground_track_propagates_source(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """get_ground_track passes source to _fetch_satellites."""
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch.object(
                svc,
                "_fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ) as mock_fetch,
            patch(
                "backend.modules.globe_3d.service.propagate_orbit",
                new_callable=AsyncMock,
                return_value=[
                    {"time": "t", "lat": 10.0, "lon": 20.0, "alt_km": 408.0, "velocity_km_s": 7.66}
                ],
            ),
        ):
            await svc.get_ground_track(25544, source="spacetrack")

        mock_fetch.assert_awaited_once_with(norad_ids=[25544], source="spacetrack")

    async def test_visibility_propagates_source(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """check_satellite_visibility passes source to _fetch_satellites."""
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch.object(
                svc,
                "_fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ) as mock_fetch,
            patch(
                "backend.modules.globe_3d.service.check_visibility",
                new_callable=AsyncMock,
                return_value={
                    "altitude_deg": 45.0,
                    "azimuth_deg": 135.0,
                    "distance_km": 450.0,
                    "is_visible": True,
                },
            ),
        ):
            await svc.check_satellite_visibility(25544, 48.86, 2.35, source="spacetrack")

        mock_fetch.assert_awaited_once_with(norad_ids=[25544], source="spacetrack")

    async def test_orbital_info_propagates_source(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """get_orbital_info passes source to _fetch_satellites."""
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch.object(
                svc,
                "_fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ) as mock_fetch,
            patch(
                "backend.modules.globe_3d.service.get_orbit_info",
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
            ),
        ):
            await svc.get_orbital_info(25544, source="combined")

        mock_fetch.assert_awaited_once_with(norad_ids=[25544], source="combined")

    async def test_ground_track_default_source_celestrak(
        self, test_session: AsyncSession, cache: RedisCache
    ):
        """get_ground_track defaults to source='celestrak'."""
        svc = Globe3DService(db=test_session, cache=cache)
        sat = _make_satellite()

        with (
            patch.object(
                svc,
                "_fetch_satellites",
                new_callable=AsyncMock,
                return_value=[sat],
            ) as mock_fetch,
            patch(
                "backend.modules.globe_3d.service.propagate_orbit",
                new_callable=AsyncMock,
                return_value=[
                    {"time": "t", "lat": 10.0, "lon": 20.0, "alt_km": 408.0, "velocity_km_s": 7.66}
                ],
            ),
        ):
            await svc.get_ground_track(25544)

        mock_fetch.assert_awaited_once_with(norad_ids=[25544], source="celestrak")

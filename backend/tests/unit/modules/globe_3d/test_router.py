"""Tests for Globe 3D router and module registration."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.base_module import ModuleTier

if TYPE_CHECKING:
    from httpx import AsyncClient

MODULE_PREFIX = "/api/v1/modules/globe-3d"


# -- Module manifest ----------------------------------------------------------


class TestModuleManifest:
    def test_manifest_name(self):
        from backend.modules.globe_3d import Globe3DModule

        m = Globe3DModule()
        assert m.manifest.name == "globe_3d"

    def test_manifest_tier(self):
        from backend.modules.globe_3d import Globe3DModule

        m = Globe3DModule()
        assert m.manifest.tier == ModuleTier.PREMIUM

    def test_manifest_version(self):
        from backend.modules.globe_3d import Globe3DModule

        m = Globe3DModule()
        assert m.manifest.version == "0.11.0"

    def test_prefix(self):
        from backend.modules.globe_3d import Globe3DModule

        m = Globe3DModule()
        assert m.prefix == "/globe-3d"

    def test_module_registered_in_registry(self):
        from backend.core.module_registry import ModuleRegistry
        from backend.modules.globe_3d import Globe3DModule

        registry = ModuleRegistry()
        registry.register(Globe3DModule())
        assert "globe_3d" in registry._modules


# -- Auth required ------------------------------------------------------------


class TestAuthRequired:
    """All endpoints require authentication."""

    @pytest.mark.anyio
    async def test_czml_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.post(f"{MODULE_PREFIX}/czml", json={})
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_ground_track_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/ground-track/25544")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_visibility_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.post(
            f"{MODULE_PREFIX}/visibility",
            json={"observer_lat": 48.86, "observer_lon": 2.35},
        )
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_orbital_info_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/orbital-info/25544")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_views_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/views")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_tracked_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/tracked")
        assert resp.status_code == 401


# -- PREMIUM required ---------------------------------------------------------


class TestPremiumRequired:
    """PREMIUM tier required (403 for free user)."""

    @pytest.mark.anyio
    async def test_czml_free_user_403(
        self, g3d_client: AsyncClient, g3d_auth_headers: dict
    ):
        resp = await g3d_client.post(
            f"{MODULE_PREFIX}/czml",
            json={"norad_ids": [25544]},
            headers=g3d_auth_headers,
        )
        assert resp.status_code == 403

    @pytest.mark.anyio
    async def test_views_free_user_403(
        self, g3d_client: AsyncClient, g3d_auth_headers: dict
    ):
        resp = await g3d_client.get(
            f"{MODULE_PREFIX}/views",
            headers=g3d_auth_headers,
        )
        assert resp.status_code == 403


# -- CZML endpoints -----------------------------------------------------------


class TestCZMLEndpoint:
    @pytest.mark.anyio
    async def test_czml_by_norad_ids(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_resp = MagicMock()
        mock_resp.czml = [{"id": "document"}, {"id": "sat_25544"}]
        mock_resp.object_count = 1

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.generate_czml.return_value = mock_resp
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/czml",
                json={"norad_ids": [25544]},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["object_count"] == 1

    @pytest.mark.anyio
    async def test_czml_by_category(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_resp = MagicMock()
        mock_resp.czml = [{"id": "document"}]
        mock_resp.object_count = 0

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.generate_czml.return_value = mock_resp
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/czml",
                json={"category": "stations"},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200


# -- Ground track endpoints ---------------------------------------------------


class TestGroundTrackEndpoint:
    @pytest.mark.anyio
    async def test_ground_track(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_resp = MagicMock()
        mock_resp.norad_id = 25544
        mock_resp.points = []
        mock_resp.duration_minutes = 90

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.get_ground_track.return_value = mock_resp
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/ground-track/25544",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json()["norad_id"] == 25544


# -- Visibility endpoint ------------------------------------------------------


class TestVisibilityEndpoint:
    @pytest.mark.anyio
    async def test_visibility(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_resp = MagicMock()
        mock_resp.norad_id = 25544
        mock_resp.altitude_deg = 45.2
        mock_resp.azimuth_deg = 135.6
        mock_resp.distance_km = 450.2
        mock_resp.is_visible = True

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.check_satellite_visibility.return_value = mock_resp
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/visibility?norad_id=25544",
                json={"observer_lat": 48.86, "observer_lon": 2.35},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json()["is_visible"] is True


# -- Orbital info endpoint ----------------------------------------------------


class TestOrbitalInfoEndpoint:
    @pytest.mark.anyio
    async def test_orbital_info(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_resp = MagicMock()
        mock_resp.norad_id = 25544
        mock_resp.orbit_type = "LEO"
        mock_resp.inclination_deg = 51.64
        mock_resp.eccentricity = 0.0001402
        mock_resp.period_minutes = 92.87
        mock_resp.altitude_km_approx = 408.0
        mock_resp.raan_deg = 213.58
        mock_resp.arg_perigee_deg = 304.25
        mock_resp.mean_motion_rev_day = 15.49
        mock_resp.error = None

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.get_orbital_info.return_value = mock_resp
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/orbital-info/25544",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json()["orbit_type"] == "LEO"


# -- Views CRUD endpoints ----------------------------------------------------


class TestViewsEndpoints:
    @pytest.mark.anyio
    async def test_create_view(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_view = MagicMock()
        mock_view.id = "00000000-0000-0000-0000-000000000001"
        mock_view.user_id = "00000000-0000-0000-0000-000000000002"
        mock_view.name = "Test"
        mock_view.description = None
        mock_view.camera_position = {"longitude": 0, "latitude": 0, "height": 1000}
        mock_view.camera_orientation = None
        mock_view.tracked_object_ids = None
        mock_view.filters = None
        mock_view.is_default = False
        mock_view.created_at = "2026-01-01T00:00:00"
        mock_view.updated_at = None

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.create_view.return_value = mock_view
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/views",
                json={
                    "name": "Test",
                    "camera_position": {"longitude": 0, "latitude": 0, "height": 1000},
                },
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 201

    @pytest.mark.anyio
    async def test_list_views(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.list_views.return_value = []
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/views",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200

    @pytest.mark.anyio
    async def test_get_view(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_view = MagicMock()
        mock_view.id = "00000000-0000-0000-0000-000000000001"
        mock_view.user_id = "00000000-0000-0000-0000-000000000002"
        mock_view.name = "Test"
        mock_view.description = None
        mock_view.camera_position = {"longitude": 0, "latitude": 0, "height": 1000}
        mock_view.camera_orientation = None
        mock_view.tracked_object_ids = None
        mock_view.filters = None
        mock_view.is_default = False
        mock_view.created_at = "2026-01-01T00:00:00"
        mock_view.updated_at = None

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.get_view.return_value = mock_view
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/views/00000000-0000-0000-0000-000000000001",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200

    @pytest.mark.anyio
    async def test_delete_view(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.delete_view.return_value = None
            mock_build.return_value = svc

            resp = await g3d_client.delete(
                f"{MODULE_PREFIX}/views/00000000-0000-0000-0000-000000000001",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 204


# -- Tracked object endpoints -------------------------------------------------


class TestTrackedEndpoints:
    @pytest.mark.anyio
    async def test_list_tracked(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.list_tracked.return_value = []
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/tracked",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200

    @pytest.mark.anyio
    async def test_track_object(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_obj = MagicMock()
        mock_obj.id = "00000000-0000-0000-0000-000000000001"
        mock_obj.user_id = "00000000-0000-0000-0000-000000000002"
        mock_obj.norad_id = 25544
        mock_obj.custom_label = None
        mock_obj.custom_color = None
        mock_obj.notes = None
        mock_obj.is_favorite = False
        mock_obj.created_at = "2026-01-01T00:00:00"

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.track_object.return_value = mock_obj
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/tracked",
                json={"norad_id": 25544},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 201

    @pytest.mark.anyio
    async def test_untrack_object(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.untrack_object.return_value = None
            mock_build.return_value = svc

            resp = await g3d_client.delete(
                f"{MODULE_PREFIX}/tracked/00000000-0000-0000-0000-000000000001",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 204

    @pytest.mark.anyio
    async def test_tracked_czml(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict
    ):
        mock_resp = MagicMock()
        mock_resp.czml = [{"id": "document"}]
        mock_resp.object_count = 0

        with patch(
            "backend.modules.globe_3d.router._build_service",
        ) as mock_build:
            svc = AsyncMock()
            svc.get_tracked_czml.return_value = mock_resp
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/tracked/czml",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200

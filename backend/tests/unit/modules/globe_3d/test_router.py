"""Tests for Globe 3D router and module registration."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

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

    async def test_czml_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.post(f"{MODULE_PREFIX}/czml", json={})
        assert resp.status_code == 401

    async def test_ground_track_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/ground-track/25544")
        assert resp.status_code == 401

    async def test_visibility_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.post(
            f"{MODULE_PREFIX}/visibility",
            json={"observer_lat": 48.86, "observer_lon": 2.35},
        )
        assert resp.status_code == 401

    async def test_orbital_info_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/orbital-info/25544")
        assert resp.status_code == 401

    async def test_views_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/views")
        assert resp.status_code == 401

    async def test_tracked_no_auth(self, g3d_client: AsyncClient):
        resp = await g3d_client.get(f"{MODULE_PREFIX}/tracked")
        assert resp.status_code == 401


# -- CZML endpoints -----------------------------------------------------------


class TestCZMLEndpoint:
    async def test_czml_by_norad_ids(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_czml_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.generate_czml.return_value = mock_czml_response(object_count=1)
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/czml",
                json={"norad_ids": [25544]},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["object_count"] == 1
        assert len(data["czml"]) == 2
        svc.generate_czml.assert_called_once()

    async def test_czml_by_category(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_czml_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.generate_czml.return_value = mock_czml_response(object_count=0)
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/czml",
                json={"category": "stations"},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json()["object_count"] == 0
        svc.generate_czml.assert_called_once()


# -- Ground track endpoints ---------------------------------------------------


class TestGroundTrackEndpoint:
    async def test_ground_track(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_ground_track_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.get_ground_track.return_value = mock_ground_track_response()
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/ground-track/25544",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["norad_id"] == 25544
        assert data["duration_minutes"] == 90
        assert isinstance(data["points"], list)
        svc.get_ground_track.assert_called_once_with(25544, 90, 60, source="celestrak")

    async def test_ground_track_with_source(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_ground_track_response
    ):
        """#174: source query param is forwarded to service."""
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.get_ground_track.return_value = mock_ground_track_response()
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/ground-track/25544?source=spacetrack",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        svc.get_ground_track.assert_called_once_with(25544, 90, 60, source="spacetrack")


# -- Visibility endpoint ------------------------------------------------------


class TestVisibilityEndpoint:
    async def test_visibility(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_visibility_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.check_satellite_visibility.return_value = mock_visibility_response()
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/visibility?norad_id=25544",
                json={"observer_lat": 48.86, "observer_lon": 2.35},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["is_visible"] is True
        assert data["norad_id"] == 25544
        assert data["altitude_deg"] == 45.2
        assert data["distance_km"] == 450.2
        svc.check_satellite_visibility.assert_called_once_with(
            25544, 48.86, 2.35, 0, source="celestrak"
        )

    async def test_visibility_with_source(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_visibility_response
    ):
        """#174: source in body is forwarded to service."""
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.check_satellite_visibility.return_value = mock_visibility_response()
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/visibility?norad_id=25544",
                json={"observer_lat": 48.86, "observer_lon": 2.35, "source": "combined"},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        svc.check_satellite_visibility.assert_called_once_with(
            25544, 48.86, 2.35, 0, source="combined"
        )


# -- Orbital info endpoint ----------------------------------------------------


class TestOrbitalInfoEndpoint:
    async def test_orbital_info(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_orbital_info_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.get_orbital_info.return_value = mock_orbital_info_response()
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/orbital-info/25544",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["orbit_type"] == "LEO"
        assert data["norad_id"] == 25544
        assert data["inclination_deg"] == 51.64
        assert data["period_minutes"] == 92.87
        svc.get_orbital_info.assert_called_once_with(25544, source="celestrak")

    async def test_orbital_info_with_source(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_orbital_info_response
    ):
        """#174: source query param is forwarded to service."""
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.get_orbital_info.return_value = mock_orbital_info_response()
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/orbital-info/25544?source=spacetrack",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        svc.get_orbital_info.assert_called_once_with(25544, source="spacetrack")


# -- Views CRUD endpoints ----------------------------------------------------


class TestViewsEndpoints:
    async def test_create_view(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_view_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.create_view.return_value = mock_view_response(name="Test")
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
        data = resp.json()
        assert data["name"] == "Test"
        assert data["camera_position"] == {"longitude": 0, "latitude": 0, "height": 1000}
        svc.create_view.assert_called_once()

    async def test_list_views(self, g3d_client: AsyncClient, g3d_premium_headers: dict):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.list_views.return_value = []
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/views",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json() == []
        svc.list_views.assert_called_once()

    async def test_get_view(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_view_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.get_view.return_value = mock_view_response()
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/views/00000000-0000-0000-0000-000000000001",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Test"
        assert data["is_default"] is False
        svc.get_view.assert_called_once()

    async def test_delete_view(self, g3d_client: AsyncClient, g3d_premium_headers: dict):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.delete_view.return_value = None
            mock_build.return_value = svc

            resp = await g3d_client.delete(
                f"{MODULE_PREFIX}/views/00000000-0000-0000-0000-000000000001",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 204
        svc.delete_view.assert_called_once()


# -- Tracked object endpoints -------------------------------------------------


class TestTrackedEndpoints:
    async def test_list_tracked(self, g3d_client: AsyncClient, g3d_premium_headers: dict):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.list_tracked.return_value = []
            mock_build.return_value = svc

            resp = await g3d_client.get(
                f"{MODULE_PREFIX}/tracked",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json() == []
        svc.list_tracked.assert_called_once()

    async def test_track_object(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_tracked_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.track_object.return_value = mock_tracked_response(norad_id=25544)
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/tracked",
                json={"norad_id": 25544},
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["norad_id"] == 25544
        assert data["is_favorite"] is False
        svc.track_object.assert_called_once()

    async def test_untrack_object(self, g3d_client: AsyncClient, g3d_premium_headers: dict):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.untrack_object.return_value = None
            mock_build.return_value = svc

            resp = await g3d_client.delete(
                f"{MODULE_PREFIX}/tracked/00000000-0000-0000-0000-000000000001",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 204
        svc.untrack_object.assert_called_once()

    async def test_tracked_czml(
        self, g3d_client: AsyncClient, g3d_premium_headers: dict, mock_czml_response
    ):
        with patch("backend.modules.globe_3d.router._build_service") as mock_build:
            svc = AsyncMock()
            svc.get_tracked_czml.return_value = mock_czml_response(object_count=0)
            mock_build.return_value = svc

            resp = await g3d_client.post(
                f"{MODULE_PREFIX}/tracked/czml",
                headers=g3d_premium_headers,
            )

        assert resp.status_code == 200
        assert resp.json()["object_count"] == 0
        svc.get_tracked_czml.assert_called_once()

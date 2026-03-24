"""E2E tests for Globe 3D module (/api/v1/modules/globe-3d/)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

from backend.modules.globe_3d.schemas import (
    CZMLResponse,
    GroundTrackPoint,
    GroundTrackResponse,
    OrbitalInfoResponse,
    VisibilityResponse,
)

if TYPE_CHECKING:
    from httpx import AsyncClient

pytestmark = pytest.mark.e2e

G3D = "/api/v1/modules/globe-3d"


# ---------------------------------------------------------------------------
# Tier enforcement
# ---------------------------------------------------------------------------


class TestTierEnforcement:
    async def test_free_user_blocked_403(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        """FREE-tier user gets 403 on PREMIUM module."""
        resp = await e2e_client.get(f"{G3D}/views", headers=user_headers)
        assert resp.status_code == 403

    async def test_no_auth_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(f"{G3D}/views")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# CZML
# ---------------------------------------------------------------------------


class TestCZML:
    async def test_generate_czml(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.globe_3d.service.Globe3DService.generate_czml",
            new_callable=AsyncMock,
            return_value=CZMLResponse(
                czml=[{"id": "document", "name": "test"}],
                object_count=1,
                warnings=[],
            ),
        ):
            resp = await e2e_client.post(
                f"{G3D}/czml",
                headers=premium_headers,
                json={"norad_ids": [25544]},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "czml" in data
        assert "object_count" in data


# ---------------------------------------------------------------------------
# Ground Track
# ---------------------------------------------------------------------------


class TestGroundTrack:
    async def test_ground_track(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.globe_3d.service.Globe3DService.get_ground_track",
            new_callable=AsyncMock,
            return_value=GroundTrackResponse(
                norad_id=25544,
                points=[
                    GroundTrackPoint(lat=51.6, lon=-0.1, alt_km=420.0, time="2026-01-01T00:00:00Z")
                ],
                duration_minutes=90,
            ),
        ):
            resp = await e2e_client.get(f"{G3D}/ground-track/25544", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["norad_id"] == 25544
        assert "points" in data


# ---------------------------------------------------------------------------
# Visibility
# ---------------------------------------------------------------------------


class TestVisibility:
    async def test_check_visibility(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.globe_3d.service.Globe3DService.check_satellite_visibility",
            new_callable=AsyncMock,
            return_value=VisibilityResponse(
                norad_id=25544,
                altitude_deg=45.0,
                azimuth_deg=180.0,
                distance_km=500.0,
                is_visible=True,
            ),
        ):
            resp = await e2e_client.post(
                f"{G3D}/visibility",
                params={"norad_id": 25544},
                headers=premium_headers,
                json={
                    "observer_lat": 48.85,
                    "observer_lon": 2.35,
                    "observer_alt": 0,
                },
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["norad_id"] == 25544
        assert "is_visible" in data


# ---------------------------------------------------------------------------
# Orbital Info
# ---------------------------------------------------------------------------


class TestOrbitalInfo:
    async def test_orbital_info(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.globe_3d.service.Globe3DService.get_orbital_info",
            new_callable=AsyncMock,
            return_value=OrbitalInfoResponse(
                norad_id=25544,
                inclination_deg=51.6,
                eccentricity=0.0007,
                period_minutes=92.6,
                altitude_km_approx=420.0,
                orbit_type="LEO",
                raan_deg=None,
                arg_perigee_deg=None,
                mean_motion_rev_day=None,
                error=None,
            ),
        ):
            resp = await e2e_client.get(f"{G3D}/orbital-info/25544", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["norad_id"] == 25544
        assert "inclination_deg" in data


# ---------------------------------------------------------------------------
# Saved Views
# ---------------------------------------------------------------------------


class TestSavedViews:
    async def test_list_views_empty(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{G3D}/views", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    async def test_crud_view(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        # Create
        resp = await e2e_client.post(
            f"{G3D}/views",
            headers=premium_headers,
            json={
                "name": "ISS View",
                "camera_position": {
                    "longitude": 2.35,
                    "latitude": 48.85,
                    "height": 10000000,
                },
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        view_id = data["id"]
        assert data["name"] == "ISS View"

        # Read
        resp = await e2e_client.get(f"{G3D}/views/{view_id}", headers=premium_headers)
        assert resp.status_code == 200
        assert resp.json()["name"] == "ISS View"

        # Update
        resp = await e2e_client.patch(
            f"{G3D}/views/{view_id}",
            headers=premium_headers,
            json={"name": "Renamed View"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Renamed View"

        # Delete
        resp = await e2e_client.delete(f"{G3D}/views/{view_id}", headers=premium_headers)
        assert resp.status_code == 204

    async def test_get_view_nonexistent_404(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.get(f"{G3D}/views/{fake_id}", headers=premium_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Tracked Objects
# ---------------------------------------------------------------------------


class TestTrackedObjects:
    async def test_list_tracked_empty(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{G3D}/tracked", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    async def test_crud_tracked(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        # Create
        resp = await e2e_client.post(
            f"{G3D}/tracked",
            headers=premium_headers,
            json={"norad_id": 25544, "custom_label": "ISS", "custom_color": "#FF0000"},
        )
        assert resp.status_code == 201
        data = resp.json()
        tracked_id = data["id"]
        assert data["norad_id"] == 25544
        assert data["custom_label"] == "ISS"

        # Update
        resp = await e2e_client.patch(
            f"{G3D}/tracked/{tracked_id}",
            headers=premium_headers,
            json={"custom_label": "ISS Renamed"},
        )
        assert resp.status_code == 200
        assert resp.json()["custom_label"] == "ISS Renamed"

        # Delete
        resp = await e2e_client.delete(f"{G3D}/tracked/{tracked_id}", headers=premium_headers)
        assert resp.status_code == 204

    async def test_delete_tracked_nonexistent_404(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.delete(f"{G3D}/tracked/{fake_id}", headers=premium_headers)
        assert resp.status_code == 404

    async def test_track_nonexistent_norad_404(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        """GH-419: POST /tracked with unknown NORAD ID returns 404."""
        with patch(
            "backend.shared.data_sources.satellite_repository.SatelliteRepository.exists_by_norad_id",
            new_callable=AsyncMock,
            return_value=False,
        ):
            resp = await e2e_client.post(
                f"{G3D}/tracked",
                headers=premium_headers,
                json={"norad_id": 99999},
            )
        assert resp.status_code == 404

    async def test_tracked_invalid_color_422(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.post(
            f"{G3D}/tracked",
            headers=premium_headers,
            json={"norad_id": 25544, "custom_color": "not-a-color"},
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Tracked CZML
# ---------------------------------------------------------------------------


class TestTrackedCZML:
    async def test_tracked_czml(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.globe_3d.service.Globe3DService.get_tracked_czml",
            new_callable=AsyncMock,
            return_value=CZMLResponse(
                czml=[{"id": "document", "name": "tracked"}],
                object_count=0,
                warnings=[],
            ),
        ):
            resp = await e2e_client.post(f"{G3D}/tracked/czml", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "czml" in data

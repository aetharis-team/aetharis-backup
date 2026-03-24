"""E2E tests for Launch Risk module (/api/v1/modules/launch-risk/)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

if TYPE_CHECKING:
    from httpx import AsyncClient

pytestmark = pytest.mark.e2e

LR = "/api/v1/modules/launch-risk"


# ---------------------------------------------------------------------------
# Tier enforcement
# ---------------------------------------------------------------------------


class TestTierEnforcement:
    async def test_free_user_blocked_403(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        """FREE-tier user gets 403 on non-public PREMIUM endpoint."""
        resp = await e2e_client.get(f"{LR}/orbital-data", headers=user_headers)
        assert resp.status_code == 403

    async def test_free_user_public_endpoint_200(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        """FREE-tier user can access public endpoints on PREMIUM module."""
        resp = await e2e_client.get(f"{LR}/sites", headers=user_headers)
        assert resp.status_code == 200

    async def test_no_auth_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(f"{LR}/sites")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Launch Sites
# ---------------------------------------------------------------------------


class TestSites:
    async def test_list_sites(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/sites", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "sites" in data
        assert data["count"] > 0
        site = data["sites"][0]
        assert "name" in site
        assert "lat" in site
        assert "lon" in site

    async def test_get_site_known(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/sites/Vandenberg", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Vandenberg"

    async def test_get_site_unknown_404(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/sites/Atlantis", headers=premium_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Target Orbits
# ---------------------------------------------------------------------------


class TestOrbits:
    async def test_list_orbits(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/orbits", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "orbits" in data
        assert data["count"] > 0

    async def test_get_orbit_known(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/orbits/LEO (400km)", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "alt_min" in data

    async def test_get_orbit_unknown_404(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/orbits/XLEO", headers=premium_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# TLE
# ---------------------------------------------------------------------------


class TestTLE:
    async def test_tle_categories(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/tle/categories", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "categories" in data
        assert isinstance(data["categories"], dict)

    async def test_tle_by_category(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.launch_risk.service.RiskService.get_tle_by_category",
            new_callable=AsyncMock,
            return_value={"category": "stations", "count": 2, "satellites": []},
        ):
            resp = await e2e_client.get(f"{LR}/tle/stations", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["category"] == "stations"

    async def test_tle_unknown_category_404(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/tle/nonexistent", headers=premium_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# SpaceTrack
# ---------------------------------------------------------------------------


class TestSpaceTrack:
    async def test_spacetrack_status(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{LR}/spacetrack/status", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "available" in data

    async def test_spacetrack_objects(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.launch_risk.service.RiskService.get_spacetrack_objects",
            new_callable=AsyncMock,
            return_value={"count": 0, "objects": []},
        ):
            resp = await e2e_client.get(f"{LR}/spacetrack/objects", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "objects" in data


# ---------------------------------------------------------------------------
# Orbital Data
# ---------------------------------------------------------------------------


class TestOrbitalData:
    async def test_orbital_data(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.launch_risk.service.RiskService.get_orbital_data",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "objects": [],
                "filtered_count": 0,
                "by_type": {},
            },
        ):
            resp = await e2e_client.get(f"{LR}/orbital-data", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True


# ---------------------------------------------------------------------------
# Data Sources Status
# ---------------------------------------------------------------------------


class TestDataSourcesStatus:
    async def test_data_sources_status(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.launch_risk.service.RiskService.get_data_sources_status",
            new_callable=AsyncMock,
            return_value={
                "celestrak": {"available": True, "categories": 10},
                "spacetrack": {"available": False},
            },
        ):
            resp = await e2e_client.get(f"{LR}/data-sources/status", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "celestrak" in data
        assert "spacetrack" in data


# ---------------------------------------------------------------------------
# Assessments
# ---------------------------------------------------------------------------


class TestAssessments:
    async def test_list_assessments_empty(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        from backend.modules.launch_risk.schemas import AssessmentHistoryResponse

        with patch(
            "backend.modules.launch_risk.service.RiskService.list_assessments",
            new_callable=AsyncMock,
            return_value=AssessmentHistoryResponse(items=[], total=0),
        ):
            resp = await e2e_client.get(f"{LR}/assessments", headers=premium_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0

    async def test_get_assessment_nonexistent(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        with patch(
            "backend.modules.launch_risk.service.RiskService.get_assessment",
            new_callable=AsyncMock,
            side_effect=_not_found_error(),
        ):
            resp = await e2e_client.get(f"{LR}/assessments/{fake_id}", headers=premium_headers)
        assert resp.status_code == 404

    async def test_delete_assessment_nonexistent(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        with patch(
            "backend.modules.launch_risk.service.RiskService.delete_assessment",
            new_callable=AsyncMock,
            side_effect=_not_found_error(),
        ):
            resp = await e2e_client.delete(f"{LR}/assessments/{fake_id}", headers=premium_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Risk Assessment
# ---------------------------------------------------------------------------


class TestAssess:
    async def test_assess_risk(
        self, e2e_client: AsyncClient, premium_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.launch_risk.service.RiskService.run_assessment",
            new_callable=AsyncMock,
            return_value={
                "overall_score": 35.0,
                "risk_level": "moderate",
                "success_probability": 92.5,
                "collision_probability": 0.001,
                "conjunction_events": 3,
                "risk_factors": {
                    "debris_density": 8.0,
                    "collision_probability": 5.0,
                    "conjunction_events": 7.0,
                    "orbital_congestion": 10.0,
                    "temporal": 5.0,
                    "total": 35.0,
                },
                "high_risk_objects": [],
                "recommendations": [],
                "optimal_windows": [],
                "density_analysis": {
                    "total_objects": 100,
                    "debris_count": 30,
                    "rocket_body_count": 10,
                    "satellite_count": 60,
                    "density_per_1000km3": 0.5,
                    "risk_level": "moderate",
                    "data_available": True,
                },
                "data_warnings": [],
            },
        ):
            resp = await e2e_client.post(
                f"{LR}/assess",
                headers=premium_headers,
                json={
                    "launch_site": "Cape Canaveral",
                    "target_orbit": "LEO (400km)",
                },
            )
        assert resp.status_code == 201
        data = resp.json()
        assert "overall_score" in data
        assert "risk_level" in data
        assert "risk_factors" in data

    async def test_assess_no_auth_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(
            f"{LR}/assess",
            json={
                "launch_site": "Cape Canaveral",
                "target_orbit": "LEO (400km)",
            },
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _not_found_error():
    """Return a NotFoundError for use as side_effect."""
    from backend.core.exceptions import NotFoundError

    return NotFoundError("Not found")

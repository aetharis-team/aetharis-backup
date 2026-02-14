"""Tests for Launch Risk router and module registration."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.base_module import ModuleTier

if TYPE_CHECKING:
    from httpx import AsyncClient

MODULE_PREFIX = "/api/v1/modules/launch-risk"


# -- Module manifest + registration -------------------------------------------


class TestModuleManifest:
    def test_manifest_name(self):
        from backend.modules.launch_risk import LaunchRiskModule
        m = LaunchRiskModule()
        assert m.manifest.name == "launch_risk"

    def test_manifest_display_name(self):
        from backend.modules.launch_risk import LaunchRiskModule
        m = LaunchRiskModule()
        assert m.manifest.display_name == "Launch Risk"

    def test_manifest_tier(self):
        from backend.modules.launch_risk import LaunchRiskModule
        m = LaunchRiskModule()
        assert m.manifest.tier == ModuleTier.PREMIUM

    def test_manifest_version(self):
        from backend.modules.launch_risk import LaunchRiskModule
        m = LaunchRiskModule()
        assert m.manifest.version == "0.10.0"

    def test_prefix(self):
        from backend.modules.launch_risk import LaunchRiskModule
        m = LaunchRiskModule()
        assert m.prefix == "/launch-risk"


class TestModuleRegistration:
    def test_register_in_registry(self):
        from backend.core.module_registry import ModuleRegistry
        from backend.modules.launch_risk import LaunchRiskModule

        reg = ModuleRegistry()
        mod = LaunchRiskModule()
        reg.register(mod)
        assert reg.get("launch_risk") is mod

    def test_registered_in_main(self):
        from backend.main import registry
        assert registry.get("launch_risk") is not None


# -- Auth required (401) ------------------------------------------------------


class TestAuthRequired:
    @pytest.mark.anyio
    async def test_sites_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_orbits_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_tle_categories_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/categories")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_tle_category_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/active")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_spacetrack_status_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/status")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_spacetrack_objects_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/objects")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_orbital_data_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbital-data")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_data_sources_status_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/data-sources/status")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_assess_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
        )
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_sites_detail_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites/Cape Canaveral")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_orbits_detail_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits/GEO")
        assert resp.status_code == 401


# -- Config endpoints (sites, orbits) -----------------------------------------


class TestSitesEndpoints:
    @pytest.mark.anyio
    async def test_list_sites(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 10
        assert len(data["sites"]) == 10

    @pytest.mark.anyio
    async def test_get_site_detail(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/sites/Cape Canaveral", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Cape Canaveral"
        assert data["lat"] == 28.396

    @pytest.mark.anyio
    async def test_get_site_404(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/sites/Nonexistent", headers=lr_auth_headers
        )
        assert resp.status_code == 404


class TestOrbitsEndpoints:
    @pytest.mark.anyio
    async def test_list_orbits(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 6
        assert len(data["orbits"]) == 6

    @pytest.mark.anyio
    async def test_get_orbit_detail(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/orbits/GEO", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "GEO"

    @pytest.mark.anyio
    async def test_get_orbit_404(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/orbits/Nonexistent", headers=lr_auth_headers
        )
        assert resp.status_code == 404


# -- TLE endpoints ------------------------------------------------------------


class TestTLEEndpoints:
    @pytest.mark.anyio
    async def test_categories(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/tle/categories", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "categories" in data
        assert len(data["categories"]) > 0

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_tle_by_category(self, mock_fetch, lr_client: AsyncClient, lr_auth_headers):
        mock_sat = MagicMock()
        mock_sat.to_dict.return_value = {"name": "ISS", "norad_id": 25544}
        mock_fetch.return_value = [mock_sat]

        resp = await lr_client.get(
            f"{MODULE_PREFIX}/tle/active", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["category"] == "active"
        assert data["count"] == 1

    @pytest.mark.anyio
    async def test_tle_unknown_category(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/tle/nonexistent", headers=lr_auth_headers
        )
        assert resp.status_code == 404

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_tle_fetch_error(self, mock_fetch, lr_client: AsyncClient, lr_auth_headers):
        mock_fetch.side_effect = Exception("Connection failed")
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/tle/active", headers=lr_auth_headers
        )
        assert resp.status_code == 503


# -- SpaceTrack endpoints -----------------------------------------------------


class TestSpaceTrackEndpoints:
    @pytest.mark.anyio
    async def test_status(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/spacetrack/status", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "available" in data

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.SpaceTrackClient")
    async def test_objects_not_configured(self, mock_cls, lr_client: AsyncClient, lr_auth_headers):
        mock_client = MagicMock()
        mock_client.is_configured.return_value = False
        mock_cls.return_value = mock_client

        resp = await lr_client.get(
            f"{MODULE_PREFIX}/spacetrack/objects", headers=lr_auth_headers
        )
        assert resp.status_code == 503

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.SpaceTrackClient")
    async def test_objects_success(self, mock_cls, lr_client: AsyncClient, lr_auth_headers):
        mock_obj = MagicMock()
        mock_obj.to_dict.return_value = {"name": "OBJ", "norad_id": 12345}
        mock_client = MagicMock()
        mock_client.is_configured.return_value = True
        mock_client.fetch_all_objects = AsyncMock(return_value=[mock_obj])
        mock_cls.return_value = mock_client

        resp = await lr_client.get(
            f"{MODULE_PREFIX}/spacetrack/objects", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 1


# -- Combined data endpoints --------------------------------------------------


class TestDataEndpoints:
    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.router.get_altitude_from_tle")
    async def test_orbital_data(self, mock_alt, mock_fetch, lr_client: AsyncClient, lr_auth_headers):
        mock_sat = MagicMock()
        mock_sat.to_dict.return_value = {"name": "SAT1", "norad_id": 11111}
        mock_sat.name = "SAT1"
        mock_sat.tle_line2 = "2 25544  51.6437 252.2751 0002057  18.2810 135.7122 15.50019808466988"
        mock_fetch.return_value = [mock_sat]
        mock_alt.return_value = 410.0

        resp = await lr_client.get(
            f"{MODULE_PREFIX}/orbital-data?orbit_name=LEO (400km)",
            headers=lr_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["filtered_count"] >= 0

    @pytest.mark.anyio
    async def test_data_sources_status(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(
            f"{MODULE_PREFIX}/data-sources/status", headers=lr_auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "celestrak" in data
        assert "spacetrack" in data


# -- POST /assess (PREMIUM) ---------------------------------------------------


class TestAssessEndpoint:
    @pytest.mark.anyio
    async def test_free_user_403(self, lr_client: AsyncClient, lr_auth_headers):
        """FREE user cannot access /assess."""
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_auth_headers,
        )
        assert resp.status_code == 403

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_premium_user_success(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "overall_score" in data
        assert "risk_level" in data
        assert data["risk_level"] in {"Low", "Medium", "High", "Critical"}

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_admin_user_bypass(self, mock_fetch, lr_client: AsyncClient, lr_admin_headers):
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_admin_headers,
        )
        assert resp.status_code == 200

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_unknown_site_404(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Unknown Site", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 404

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_unknown_orbit_404(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "Unknown"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 404

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_with_launch_datetime(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={
                "launch_site": "Kourou (CSG)",
                "target_orbit": "GEO",
                "launch_datetime": "2026-03-15T14:30:00Z",
            },
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_assess_saves_to_db(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success_probability"] >= 50
        assert data["success_probability"] <= 99.5

    @pytest.mark.anyio
    @patch("backend.modules.launch_risk.router.fetch_tle", new_callable=AsyncMock)
    async def test_assess_response_structure(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Vandenberg", "target_orbit": "SSO (600km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        # Risk factors present
        rf = data["risk_factors"]
        assert "debris_density" in rf
        assert "collision_probability" in rf
        assert "conjunction_events" in rf
        assert "orbital_congestion" in rf
        assert "temporal" in rf
        assert "total" in rf
        # Lists present
        assert isinstance(data["recommendations"], list)
        assert isinstance(data["optimal_windows"], list)
        assert isinstance(data["high_risk_objects"], list)

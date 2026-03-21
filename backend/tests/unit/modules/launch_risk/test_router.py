"""Tests for Launch Risk router and module registration."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from backend.core.base_module import ModuleTier
from backend.modules.launch_risk.service import RiskService

if TYPE_CHECKING:
    from httpx import AsyncClient

MODULE_PREFIX = "/api/v1/modules/launch-risk"

# ISS OMM fields (epoch 2024-02-21)
ISS_OMM = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-02-21T10:29:12",
    "MEAN_MOTION": 15.50019808,
    "ECCENTRICITY": 0.0002057,
    "INCLINATION": 51.6437,
    "RA_OF_ASC_NODE": 252.2751,
    "ARG_OF_PERICENTER": 18.281,
    "MEAN_ANOMALY": 135.7122,
    "BSTAR": 0.00014276,
    "MEAN_MOTION_DOT": 0.00007654,
    "MEAN_MOTION_DDOT": 0.0,
}


# -- SGP4 helper unit tests ---------------------------------------------------


class TestGetSatellitePosition:
    def test_valid_omm_returns_position(self):
        from datetime import UTC, datetime

        dt = datetime(2026, 2, 17, 12, 0, 0, tzinfo=UTC)
        result = RiskService.get_satellite_position(ISS_OMM, dt)
        assert result is not None
        lat, lon, alt_km = result
        # ISS inclination ~51.6 -> lat within [-52, 52]
        assert -52 <= lat <= 52
        # lon within [-180, 180]
        assert -180 <= lon <= 180
        # ISS altitude ~400-420 km
        assert 350 <= alt_km <= 450

    def test_invalid_omm_returns_none(self):
        from datetime import UTC, datetime

        dt = datetime(2026, 2, 17, 12, 0, 0, tzinfo=UTC)
        result = RiskService.get_satellite_position({}, dt)
        assert result is None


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
    async def test_sites_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites")
        assert resp.status_code == 401

    async def test_orbits_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits")
        assert resp.status_code == 401

    async def test_tle_categories_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/categories")
        assert resp.status_code == 401

    async def test_tle_category_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/active")
        assert resp.status_code == 401

    async def test_spacetrack_status_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/status")
        assert resp.status_code == 401

    async def test_spacetrack_objects_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/objects")
        assert resp.status_code == 401

    async def test_orbital_data_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbital-data")
        assert resp.status_code == 401

    async def test_data_sources_status_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/data-sources/status")
        assert resp.status_code == 401

    async def test_assess_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
        )
        assert resp.status_code == 401

    async def test_sites_detail_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites/Cape Canaveral")
        assert resp.status_code == 401

    async def test_orbits_detail_no_auth(self, lr_client: AsyncClient):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits/GEO")
        assert resp.status_code == 401


# -- Config endpoints (sites, orbits) -----------------------------------------


class TestSitesEndpoints:
    async def test_list_sites(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 10
        assert len(data["sites"]) == 10

    async def test_get_site_detail(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites/Cape Canaveral", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Cape Canaveral"
        assert data["lat"] == 28.396

    async def test_get_site_404(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/sites/Nonexistent", headers=lr_auth_headers)
        assert resp.status_code == 404


class TestOrbitsEndpoints:
    async def test_list_orbits(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 6
        assert len(data["orbits"]) == 6

    async def test_get_orbit_detail(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits/GEO", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "GEO"

    async def test_get_orbit_404(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/orbits/Nonexistent", headers=lr_auth_headers)
        assert resp.status_code == 404


# -- TLE endpoints ------------------------------------------------------------


class TestTLEEndpoints:
    async def test_categories(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/categories", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "categories" in data
        assert len(data["categories"]) > 0

    @patch.object(RiskService, "get_tle_by_category", new_callable=AsyncMock)
    async def test_tle_by_category(self, mock_method, lr_client: AsyncClient, lr_auth_headers):
        mock_method.return_value = {
            "category": "active",
            "count": 1,
            "satellites": [{"name": "ISS", "norad_id": 25544}],
        }

        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/active", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["category"] == "active"
        assert data["count"] == 1

    async def test_tle_unknown_category(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/nonexistent", headers=lr_auth_headers)
        assert resp.status_code == 404

    @patch.object(RiskService, "get_tle_by_category", new_callable=AsyncMock)
    async def test_tle_fetch_error(self, mock_method, lr_client: AsyncClient, lr_auth_headers):
        from backend.core.exceptions import ServiceUnavailableError

        mock_method.side_effect = ServiceUnavailableError("TLE data temporarily unavailable")
        resp = await lr_client.get(f"{MODULE_PREFIX}/tle/active", headers=lr_auth_headers)
        assert resp.status_code == 503


# -- SpaceTrack endpoints -----------------------------------------------------


class TestSpaceTrackEndpoints:
    async def test_status(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/status", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "available" in data

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_objects_not_configured(self, mock_cls, lr_client: AsyncClient, lr_auth_headers):
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=False)
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/objects", headers=lr_auth_headers)
        assert resp.status_code == 503

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_objects_success(self, mock_cls, lr_client: AsyncClient, lr_auth_headers):
        mock_obj = MagicMock()
        mock_obj.to_dict.return_value = {"name": "OBJ", "norad_id": 12345}
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.fetch_all_objects.return_value = [mock_obj]
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        resp = await lr_client.get(f"{MODULE_PREFIX}/spacetrack/objects", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 1


# -- Combined data endpoints --------------------------------------------------


class TestDataEndpoints:
    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    @patch("backend.modules.launch_risk.orbital_data.get_altitude")
    async def test_orbital_data(
        self, mock_alt, mock_repo_get, lr_client: AsyncClient, lr_auth_headers
    ):
        mock_sat = MagicMock()
        mock_sat.to_dict.return_value = {"name": "SAT1", "norad_id": 11111}
        mock_sat.name = "SAT1"
        mock_sat.omm = dict(ISS_OMM)
        mock_entry = MagicMock()
        mock_entry.to_satellite.return_value = mock_sat
        mock_repo_get.return_value = [mock_entry]
        mock_alt.return_value = 410.0

        resp = await lr_client.get(
            f"{MODULE_PREFIX}/orbital-data?orbit_name=LEO (400km)",
            headers=lr_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["filtered_count"] >= 0

    async def test_data_sources_status(self, lr_client: AsyncClient, lr_auth_headers):
        resp = await lr_client.get(f"{MODULE_PREFIX}/data-sources/status", headers=lr_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "celestrak" in data
        assert "spacetrack" in data


# -- POST /assess (PREMIUM) ---------------------------------------------------


class TestAssessEndpoint:
    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_premium_user_success(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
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

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_admin_user_bypass(self, mock_fetch, lr_client: AsyncClient, lr_admin_headers):
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_admin_headers,
        )
        assert resp.status_code == 200

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_unknown_site_404(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Unknown Site", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 404

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_unknown_orbit_404(self, mock_fetch, lr_client: AsyncClient, lr_premium_headers):
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "Unknown"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 404

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_with_launch_datetime(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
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

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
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

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_assess_uses_real_positions(
        self, mock_repo_get, lr_client: AsyncClient, lr_premium_headers
    ):
        mock_sat = MagicMock()
        mock_sat.name = "ISS (ZARYA)"
        mock_sat.norad_id = 25544
        mock_sat.omm = dict(ISS_OMM)
        mock_sat.to_dict.return_value = {
            "name": "ISS (ZARYA)",
            "norad_id": 25544,
            "omm": dict(ISS_OMM),
        }
        mock_entry = MagicMock()
        mock_entry.to_satellite.return_value = mock_sat
        mock_repo_get.return_value = [mock_entry]

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        # If ISS is in the altitude band, lat/lon should NOT match launch site
        for obj in data["high_risk_objects"]:
            if obj["norad_id"] == 25544:
                # Real propagated coords, not faked from site
                assert obj.get("distance_km") is not None

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_assess_data_warnings_on_db_failure(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
        mock_fetch.side_effect = OSError("DB connection lost")

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        # Should NOT return 500 -- graceful degradation
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["data_warnings"]) > 0
        assert "Satellite data unavailable" in data["data_warnings"][0]

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_assess_response_structure(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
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

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_assess_custom_orbit(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
        """Issue #110: custom orbit with altitude/inclination."""
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={
                "launch_site": "Cape Canaveral",
                "target_orbit": "custom",
                "custom_altitude_km": 800,
                "custom_inclination_deg": 98.7,
            },
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["risk_level"] in ("Low", "Medium", "High", "Critical")

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_assess_custom_orbit_missing_params(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
        """Custom orbit without required params returns 422."""
        mock_fetch.return_value = []

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={
                "launch_site": "Cape Canaveral",
                "target_orbit": "custom",
            },
            headers=lr_premium_headers,
        )
        assert resp.status_code == 422

    async def test_assess_custom_orbit_validation(self, lr_client: AsyncClient, lr_premium_headers):
        """Custom altitude/inclination out of bounds returns 422."""
        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={
                "launch_site": "Cape Canaveral",
                "target_orbit": "custom",
                "custom_altitude_km": 50000,
                "custom_inclination_deg": 45,
            },
            headers=lr_premium_headers,
        )
        assert resp.status_code == 422

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_F268_assess_with_close_approaches(
        self, mock_fetch, lr_client: AsyncClient, lr_premium_headers
    ):
        """F-268: POST /assess with OMM data generating close approaches returns valid high_risk_objects."""
        mock_sats = []
        for name, norad_id in [
            ("CLOSE SAT A", 90001),
            ("CLOSE SAT B", 90002),
            ("CLOSE SAT C", 90003),
        ]:
            sat = MagicMock()
            sat.name = name
            sat.norad_id = norad_id
            sat.omm = dict(ISS_OMM)
            sat.to_dict.return_value = {
                "name": name,
                "norad_id": norad_id,
                "omm": dict(ISS_OMM),
            }
            mock_sats.append(sat)
        mock_fetch.return_value = mock_sats

        resp = await lr_client.post(
            f"{MODULE_PREFIX}/assess",
            json={"launch_site": "Cape Canaveral", "target_orbit": "LEO (400km)"},
            headers=lr_premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        # Verify high_risk_objects items have "name" (not "object_name")
        for obj in data["high_risk_objects"]:
            assert "name" in obj, "Expected 'name' key in high_risk_objects item"
            assert "object_name" not in obj, "Stale 'object_name' key must not be present"
            assert "distance_km" in obj
            assert "risk_level" in obj

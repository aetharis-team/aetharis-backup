"""Pipeline e2e: response schema validation against Pydantic models."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.modules.cosmic_queries.schemas import (
    AnomalyResponse,
    CatalogsResponse,
    ObjectResolveResponse,
    QueryResponse,
)
from backend.modules.discovery_engine.schemas import ScanResponse
from backend.modules.globe_3d.schemas import (
    CZMLResponse,
    GroundTrackResponse,
    OrbitalInfoResponse,
)
from backend.modules.launch_risk.schemas import (
    DataSourcesStatusResponse,
    SpaceTrackObjectsResponse,
    TLECategoriesResponse,
    TLEDataResponse,
)
from backend.shared.data_sources.vizier import VizierSource
from backend.shared.external_catalogs.base import ExternalMatch
from backend.shared.external_catalogs.simbad import SimbadCatalogSource
from backend.shared.external_catalogs.vsx import VSXCatalogSource
from backend.tests.e2e.pipeline.conftest import make_spacetrack_gp_list
from backend.tests.e2e.pipeline.schema_helpers import validate_schema

if TYPE_CHECKING:
    from httpx import AsyncClient

    from backend.shared.data_sources.celestrak import Satellite

pytestmark = pytest.mark.e2e

G3D_PREFIX = "/api/v1/modules/globe-3d"
LR_PREFIX = "/api/v1/modules/launch-risk"
CQ_PREFIX = "/api/v1/modules/cosmic-queries"
DE_PREFIX = "/api/v1/modules/discovery-engine"


def _make_gaia_dataframe(n_rows: int = 5) -> pd.DataFrame:
    """Minimal Gaia DataFrame -- matches existing test pattern (no extra columns)."""
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "source_id": [f"GAIA-{i}" for i in range(n_rows)],
            "ra": 83.63 + rng.uniform(-0.05, 0.05, n_rows),
            "dec": 22.01 + rng.uniform(-0.05, 0.05, n_rows),
            "phot_g_mean_mag": rng.uniform(14, 16, n_rows),
            "parallax": rng.uniform(1, 5, n_rows),
            "catalog": "gaia",
        }
    )


def _make_2mass_dataframe(n_rows: int = 5) -> pd.DataFrame:
    rng = np.random.default_rng(99)
    return pd.DataFrame(
        {
            "tmass_id": [f"2MASS-{i}" for i in range(n_rows)],
            "ra": 83.63 + rng.uniform(-0.05, 0.05, n_rows),
            "dec": 22.01 + rng.uniform(-0.05, 0.05, n_rows),
            "j_mag": rng.uniform(8, 16, n_rows),
            "h_mag": rng.uniform(7, 15, n_rows),
            "k_mag": rng.uniform(7, 15, n_rows),
            "catalog": "2mass",
        }
    )


# ---------------------------------------------------------------------------
# Celestrak schemas
# ---------------------------------------------------------------------------


class TestCelestrakSchemas:
    """Validate Globe 3D and Launch Risk response schemas from Celestrak data."""

    async def test_czml_response_schema(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        norad_ids = [s.norad_id for s in seed_satellites[:3]]
        resp = await e2e_client.post(
            f"{G3D_PREFIX}/czml",
            json={
                "norad_ids": norad_ids,
                "propagation_minutes": 10,
                "step_seconds": 60,
            },
            headers=premium_headers,
        )
        result = validate_schema(resp, CZMLResponse)
        assert isinstance(result.czml, list)
        assert isinstance(result.object_count, int)
        assert isinstance(result.warnings, list)
        if result.czml:
            assert result.czml[0].get("id") == "document"

    async def test_orbital_info_response_schema(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        norad_id = seed_satellites[0].norad_id
        resp = await e2e_client.get(
            f"{G3D_PREFIX}/orbital-info/{norad_id}",
            headers=premium_headers,
        )
        result = validate_schema(resp, OrbitalInfoResponse)
        assert result.norad_id == norad_id
        # All optional fields should be present (not necessarily non-None)
        for field_name in (
            "inclination_deg",
            "eccentricity",
            "period_minutes",
            "altitude_km_approx",
            "orbit_type",
            "raan_deg",
            "arg_perigee_deg",
            "mean_motion_rev_day",
            "error",
        ):
            assert hasattr(result, field_name)

    async def test_tle_data_response_schema(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        resp = await e2e_client.get(
            f"{LR_PREFIX}/tle/stations",
            headers=premium_headers,
        )
        result = validate_schema(resp, TLEDataResponse)
        assert result.category == "stations"
        assert isinstance(result.count, int)
        assert isinstance(result.satellites, list)
        assert result.count == len(result.satellites)
        if result.satellites:
            sat = result.satellites[0]
            for key in ("name", "norad_id", "omm"):
                assert key in sat, f"Missing key '{key}' in satellite dict"

    async def test_ground_track_response_schema(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        norad_id = seed_satellites[0].norad_id
        resp = await e2e_client.get(
            f"{G3D_PREFIX}/ground-track/{norad_id}",
            params={"duration_minutes": 10, "step_seconds": 60},
            headers=premium_headers,
        )
        result = validate_schema(resp, GroundTrackResponse)
        assert result.norad_id == norad_id
        assert result.duration_minutes == 10
        assert isinstance(result.points, list)
        if result.points:
            pt = result.points[0]
            assert isinstance(pt.lat, float)
            assert isinstance(pt.lon, float)
            assert isinstance(pt.alt_km, float)
            assert isinstance(pt.time, str)


# ---------------------------------------------------------------------------
# Cosmic Queries schemas
# ---------------------------------------------------------------------------


class TestCosmicQueriesSchemas:
    """Validate Cosmic Queries response schemas."""

    async def test_query_response_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        mock_df = _make_gaia_dataframe(10)
        with patch.object(
            VizierSource, "query_catalog", new_callable=AsyncMock, return_value=mock_df
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )
        result = validate_schema(resp, QueryResponse)
        assert result.success is True
        assert isinstance(result.count, int)
        assert isinstance(result.total_fetched, int)
        assert isinstance(result.is_truncated, bool)
        assert isinstance(result.has_more, bool)
        assert isinstance(result.data, list)

    async def test_catalogs_response_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        resp = await e2e_client.get(
            f"{CQ_PREFIX}/catalogs",
            headers=user_headers,
        )
        result = validate_schema(resp, CatalogsResponse)
        assert isinstance(result.catalogs, dict)
        assert len(result.catalogs) >= 9
        for name, info in result.catalogs.items():
            assert isinstance(name, str)
            assert hasattr(info, "name")
            assert hasattr(info, "description")
            assert hasattr(info, "bands")

    async def test_crossmatch_response_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        gaia_df = _make_gaia_dataframe(5)
        tmass_df = _make_2mass_dataframe(5)

        async def mock_query_catalog(catalog_name: str, *args, **kwargs) -> pd.DataFrame:
            if catalog_name == "gaia":
                return gaia_df
            return tmass_df

        with patch.object(
            VizierSource, "query_catalog", new_callable=AsyncMock, side_effect=mock_query_catalog
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/crossmatch",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1, "include_2mass": True},
                headers=user_headers,
            )
        result = validate_schema(resp, QueryResponse)
        assert result.success is True
        assert isinstance(result.data, list)

    async def test_resolve_response_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        with patch.object(
            VizierSource,
            "resolve_object_name",
            new_callable=AsyncMock,
            return_value={"name": "M31", "ra": 10.6847, "dec": 41.2687},
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/resolve/M31",
                headers=user_headers,
            )
        result = validate_schema(resp, ObjectResolveResponse)
        assert result.name == "M31"
        assert isinstance(result.ra, float)
        assert isinstance(result.dec, float)


# ---------------------------------------------------------------------------
# Discovery Engine schemas
# ---------------------------------------------------------------------------


class TestDiscoveryEngineSchemas:
    """Validate Discovery Engine response schemas."""

    async def test_scan_response_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        gaia_df = _make_gaia_dataframe(5)
        with (
            patch.object(
                VizierSource,
                "resolve_object_name",
                new_callable=AsyncMock,
                return_value={"name": "M31", "ra": 10.6847, "dec": 41.2687},
            ),
            patch.object(
                VizierSource, "query_catalog", new_callable=AsyncMock, return_value=gaia_df
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1},
                headers=user_headers,
            )
        result = validate_schema(resp, ScanResponse)
        assert result.success is True
        assert isinstance(result.sources_scanned, int)
        assert isinstance(result.anomalies_found, int)
        assert isinstance(result.pois_found, int)
        assert isinstance(result.pois, list)

    async def test_poi_response_with_external_matches_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Scan with match_external=True, then verify POI + ExternalMatch schemas."""
        gaia_df = _make_gaia_dataframe(3)
        simbad_match = ExternalMatch(
            name="HD 12345",
            ra=10.685,
            dec=41.269,
            magnitude=8.5,
            object_type="Star",
            source="simbad",
            extra_data={"magnitude_band": "V"},
        )
        vsx_match = ExternalMatch(
            name="V* R And",
            ra=10.686,
            dec=41.270,
            magnitude=5.8,
            object_type="Variable Star",
            source="vsx",
            extra_data={
                "variability_type": "Mira",
                "external_id": "VSX:12345",
                "magnitude_max": 5.8,
                "magnitude_min": 14.9,
                "period_days": 409.33,
            },
        )
        with (
            patch.object(
                VizierSource,
                "resolve_object_name",
                new_callable=AsyncMock,
                return_value={"name": "M31", "ra": 10.6847, "dec": 41.2687},
            ),
            patch.object(
                VizierSource, "query_catalog", new_callable=AsyncMock, return_value=gaia_df
            ),
            patch.object(
                SimbadCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                return_value=[simbad_match],
            ),
            patch.object(
                VSXCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                return_value=[vsx_match],
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1, "match_external": True},
                headers=user_headers,
            )
        result = validate_schema(resp, ScanResponse)
        assert result.success is True

        # Verify POI structure if any POIs were found
        for poi in result.pois:
            assert poi.id is not None
            assert isinstance(poi.source_id, str)
            assert isinstance(poi.ra, float)
            assert isinstance(poi.dec, float)
            assert isinstance(poi.score, float)
            assert isinstance(poi.status, str)
            assert isinstance(poi.external_matches, list)
            for match in poi.external_matches:
                assert isinstance(match.external_id, str)
                assert isinstance(match.source, str)
                assert isinstance(match.name, str)
                assert isinstance(match.separation_arcsec, float)
                assert isinstance(match.confidence, float)

    async def test_anomaly_response_schema(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Anomaly detection is pure computation -- no mocking needed."""
        rng = np.random.default_rng(42)
        data = [
            {
                "source_id": f"SRC-{i}",
                "ra": 83.63 + rng.uniform(-0.05, 0.05),
                "dec": 22.01 + rng.uniform(-0.05, 0.05),
                "phot_g_mean_mag": rng.uniform(10, 20),
                "parallax": rng.uniform(0.1, 10) if i != 0 else 999.0,  # outlier
                "bp_rp": rng.uniform(0.5, 3.0),
            }
            for i in range(20)
        ]
        resp = await e2e_client.post(
            f"{CQ_PREFIX}/anomalies",
            json={"data": data, "sigma_threshold": 2.0},
            headers=user_headers,
        )
        result = validate_schema(resp, AnomalyResponse)
        assert result.success is True
        assert isinstance(result.total_sources, int)
        assert isinstance(result.sources_with_anomalies, int)
        assert isinstance(result.total_anomalies, int)
        assert isinstance(result.anomaly_rate, float)
        assert isinstance(result.by_type, dict)
        assert isinstance(result.by_severity, dict)


# ---------------------------------------------------------------------------
# Launch Risk schemas
# ---------------------------------------------------------------------------


class TestLaunchRiskSchemas:
    """Validate Launch Risk response schemas."""

    async def test_tle_categories_response_schema(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        resp = await e2e_client.get(
            f"{LR_PREFIX}/tle/categories",
            headers=premium_headers,
        )
        result = validate_schema(resp, TLECategoriesResponse)
        assert isinstance(result.categories, dict)
        assert len(result.categories) == 13
        expected = {
            "stations",
            "active",
            "starlink",
            "oneweb",
            "visual",
            "weather",
            "noaa",
            "gps-ops",
            "galileo",
            "debris",
            "iridium-33-debris",
            "fengyun-1c-debris",
            "cosmos-1408-debris",
        }
        assert set(result.categories.keys()) == expected

    async def test_spacetrack_objects_response_schema(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        gp_data = make_spacetrack_gp_list(5)
        mock_client = MagicMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "OK"
        mock_resp.json.return_value = gp_data
        mock_resp.cookies = {}
        mock_resp.raise_for_status = MagicMock()
        # Login returns OK, GET returns data
        mock_client.post = AsyncMock(return_value=mock_resp)
        mock_client.get = AsyncMock(return_value=mock_resp)
        mock_client.aclose = AsyncMock()

        with (
            patch(
                "backend.shared.data_sources.spacetrack.httpx.AsyncClient",
                return_value=mock_client,
            ),
            patch(
                "backend.shared.data_sources.spacetrack.get_settings",
                return_value=MagicMock(
                    spacetrack_user="test@test.com",
                    spacetrack_password="secret",
                ),
            ),
        ):
            resp = await e2e_client.get(
                f"{LR_PREFIX}/spacetrack/objects",
                headers=premium_headers,
            )
        result = validate_schema(resp, SpaceTrackObjectsResponse)
        assert isinstance(result.count, int)
        assert isinstance(result.objects, list)

    async def test_data_sources_status_response_schema(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        mock_client = MagicMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [{"NORAD_CAT_ID": 25544}]
        mock_resp.raise_for_status = MagicMock()
        mock_resp.text = "OK"
        mock_resp.cookies = {}
        mock_client.get = AsyncMock(return_value=mock_resp)
        mock_client.post = AsyncMock(return_value=mock_resp)

        with patch(
            "backend.shared.data_sources.health.httpx.AsyncClient",
            return_value=mock_client,
        ):
            resp = await e2e_client.get(
                f"{LR_PREFIX}/data-sources/status",
                headers=premium_headers,
            )
        result = validate_schema(resp, DataSourcesStatusResponse)
        assert isinstance(result.celestrak.available, bool)
        assert isinstance(result.celestrak.categories, int)
        assert isinstance(result.spacetrack.available, bool)

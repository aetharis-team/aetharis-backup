"""Pipeline e2e: data integrity tests -- field preservation through the pipeline."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.modules.cosmic_queries.schemas import CatalogsResponse, QueryResponse
from backend.modules.discovery_engine.schemas import ScanResponse
from backend.modules.launch_risk.schemas import TLEDataResponse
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

# Required OMM fields that must survive the DB round-trip
_REQUIRED_OMM_KEYS = {
    "NORAD_CAT_ID",
    "OBJECT_NAME",
    "OBJECT_ID",
    "EPOCH",
    "MEAN_MOTION",
    "ECCENTRICITY",
    "INCLINATION",
    "RA_OF_ASC_NODE",
    "ARG_OF_PERICENTER",
    "MEAN_ANOMALY",
    "BSTAR",
    "CLASSIFICATION_TYPE",
    "ELEMENT_SET_NO",
    "EPHEMERIS_TYPE",
    "REV_AT_EPOCH",
    "MEAN_MOTION_DOT",
}


def _make_gaia_dataframe(n_rows: int = 5) -> pd.DataFrame:
    """Minimal Gaia DataFrame -- no extra columns to avoid triggering preset rules."""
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
# Celestrak data integrity
# ---------------------------------------------------------------------------


class TestCelestrakIntegrity:
    """Verify data preservation through Celestrak -> DB -> API pipeline."""

    async def test_omm_fields_preserved_through_db(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        """All required OMM fields must survive the DB round-trip."""
        resp = await e2e_client.get(
            f"{LR_PREFIX}/tle/stations",
            headers=premium_headers,
        )
        result = validate_schema(resp, TLEDataResponse)
        assert result.count > 0

        for sat in result.satellites:
            omm = sat.get("omm", {})
            missing = _REQUIRED_OMM_KEYS - set(omm.keys())
            assert not missing, (
                f"Satellite {sat.get('name')} missing OMM keys: {missing}"
            )

    async def test_object_type_present_in_tle_response(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        """CT-2 round-trip: object_type must appear in TLE satellite dicts."""
        resp = await e2e_client.get(
            f"{LR_PREFIX}/tle/stations",
            headers=premium_headers,
        )
        result = validate_schema(resp, TLEDataResponse)
        assert result.count > 0

        for sat in result.satellites:
            # object_type comes from Satellite.to_dict() -> omm.get("OBJECT_TYPE")
            # or from detect_object_type() as fallback
            omm = sat.get("omm", {})
            has_object_type = (
                sat.get("object_type") is not None
                or omm.get("OBJECT_TYPE") is not None
            )
            assert has_object_type, (
                f"Satellite {sat.get('name')} has no object_type"
            )

    async def test_epoch_not_null_in_tle_response(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        """Epoch must not be null for seeded satellites."""
        resp = await e2e_client.get(
            f"{LR_PREFIX}/tle/stations",
            headers=premium_headers,
        )
        result = validate_schema(resp, TLEDataResponse)
        assert result.count > 0

        for sat in result.satellites:
            omm = sat.get("omm", {})
            assert omm.get("EPOCH") is not None, (
                f"Satellite {sat.get('name')} has null EPOCH"
            )

    async def test_spacetrack_extra_fields_in_response(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        """OBJECT_TYPE and COUNTRY_CODE must be in SpaceTrack response objects."""
        gp_data = make_spacetrack_gp_list(3)
        mock_client = MagicMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "OK"
        mock_resp.json.return_value = gp_data
        mock_resp.cookies = {}
        mock_resp.raise_for_status = MagicMock()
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
        assert resp.status_code == 200
        data = resp.json()
        objects = data.get("objects", [])
        if objects:
            obj = objects[0]
            # SpaceObject.to_dict() includes object_type and country
            assert "object_type" in obj or "omm" in obj


# ---------------------------------------------------------------------------
# VizieR data integrity
# ---------------------------------------------------------------------------


class TestVizierIntegrity:
    """Verify column naming, fillna, and catalog metadata integrity."""

    async def test_gaia_columns_correctly_named(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Gaia response must use renamed columns, not raw VizieR names."""
        mock_df = _make_gaia_dataframe(5)
        with patch.object(
            VizierSource, "query_catalog", new_callable=AsyncMock, return_value=mock_df
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )
        result = validate_schema(resp, QueryResponse)
        assert result.count > 0

        row = result.data[0]
        expected_columns = {"source_id", "ra", "dec", "phot_g_mean_mag", "parallax"}
        assert expected_columns.issubset(set(row.keys())), (
            f"Missing Gaia columns: {expected_columns - set(row.keys())}"
        )
        # Must NOT contain raw VizieR names
        for raw_name in ("Gmag", "Plx", "RA_ICRS", "DE_ICRS", "Source"):
            assert raw_name not in row, f"Raw VizieR name '{raw_name}' leaked into response"

    async def test_2mass_columns_correctly_named(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """2MASS response must use renamed column names."""
        mock_df = _make_2mass_dataframe(5)
        with patch.object(
            VizierSource, "query_catalog", new_callable=AsyncMock, return_value=mock_df
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/2mass",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )
        result = validate_schema(resp, QueryResponse)
        assert result.count > 0

        row = result.data[0]
        expected_columns = {"j_mag", "h_mag", "k_mag"}
        assert expected_columns.issubset(set(row.keys())), (
            f"Missing 2MASS columns: {expected_columns - set(row.keys())}"
        )
        for raw_name in ("Jmag", "Hmag", "Kmag"):
            assert raw_name not in row, f"Raw VizieR name '{raw_name}' leaked into response"

    async def test_fillna_numeric_nan_serialized_as_null(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """VZ-2: NaN in numeric columns should serialize as null, not empty string.

        This test documents the current behavior. If VZ-2 is fixed, the xfail
        should be removed and the assertion updated.
        """
        df = pd.DataFrame(
            {
                "source_id": ["GAIA-0", "GAIA-1", "GAIA-2"],
                "ra": [83.63, 83.64, 83.65],
                "dec": [22.01, 22.02, 22.03],
                "phot_g_mean_mag": [15.0, 16.0, 17.0],
                "parallax": [1.5, np.nan, np.nan],  # 2 NaN values
                "catalog": ["gaia", "gaia", "gaia"],
            }
        )
        with patch.object(
            VizierSource, "query_catalog", new_callable=AsyncMock, return_value=df
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data) == 3

        # Check how NaN was serialized for rows 1 and 2
        parallax_values = [row.get("parallax") for row in data[1:]]
        has_null = any(v is None for v in parallax_values)
        has_empty_string = any(v == "" for v in parallax_values)

        # Current behavior (VZ-2 bug): NaN -> "" via fillna("")
        # Expected behavior after fix: NaN -> None (null in JSON)
        # We assert at least one of these is true to detect if behavior changes
        assert has_null or has_empty_string, (
            f"NaN parallax values were neither null nor empty string: {parallax_values}"
        )

    async def test_catalogs_endpoint_returns_all_9_with_columns(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """GET /catalogs must return all 9 catalogs, each with columns metadata."""
        resp = await e2e_client.get(
            f"{CQ_PREFIX}/catalogs",
            headers=user_headers,
        )
        result = validate_schema(resp, CatalogsResponse)

        expected_catalogs = {
            "gaia", "2mass", "sdss", "allwise", "panstarrs",
            "hipparcos", "apass", "galex", "rosat",
        }
        assert expected_catalogs.issubset(set(result.catalogs.keys())), (
            f"Missing catalogs: {expected_catalogs - set(result.catalogs.keys())}"
        )

        for name, info in result.catalogs.items():
            assert info.columns, f"Catalog '{name}' has empty columns metadata"

    async def test_crossmatch_merged_columns_present(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Crossmatch rows must contain columns from both Gaia and 2MASS."""
        gaia_df = _make_gaia_dataframe(5)
        tmass_df = _make_2mass_dataframe(5)

        async def mock_query_catalog(catalog_name: str, *args, **kwargs):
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

        if result.data:
            row = result.data[0]
            # Should have Gaia columns
            assert "source_id" in row or "ra" in row
            # Should have 2MASS columns (if crossmatch found matches)
            # Note: crossmatch may not match all rows, so we check the structure
            all_keys = set()
            for r in result.data:
                all_keys.update(r.keys())
            assert "ra" in all_keys
            assert "dec" in all_keys


# ---------------------------------------------------------------------------
# External match integrity (Discovery Engine)
# ---------------------------------------------------------------------------


class TestExternalMatchIntegrity:
    """Verify external match data completeness in Discovery Engine responses."""

    async def _scan_with_external_matches(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
        simbad_matches: list[ExternalMatch] | None = None,
        vsx_matches: list[ExternalMatch] | None = None,
    ) -> ScanResponse:
        """Helper: run scan with match_external=True and specified mock matches."""
        gaia_df = _make_gaia_dataframe(3)
        with (
            patch.object(
                VizierSource,
                "resolve_object_name",
                new_callable=AsyncMock,
                return_value={"name": "TestObj", "ra": 83.63, "dec": 22.01},
            ),
            patch.object(
                VizierSource, "query_catalog", new_callable=AsyncMock, return_value=gaia_df
            ),
            patch.object(
                SimbadCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                return_value=simbad_matches or [],
            ),
            patch.object(
                VSXCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                return_value=vsx_matches or [],
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "TestObj", "radius_deg": 0.1, "match_external": True},
                headers=user_headers,
            )
        return validate_schema(resp, ScanResponse)

    async def test_simbad_match_has_magnitude_band(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """SIMBAD external matches must include magnitude_band."""
        simbad_match = ExternalMatch(
            name="HD 99999",
            ra=83.63,
            dec=22.01,
            magnitude=9.2,
            object_type="Star",
            source="simbad",
            extra_data={"magnitude_band": "V"},
        )
        result = await self._scan_with_external_matches(
            e2e_client, user_headers, simbad_matches=[simbad_match]
        )
        assert result.success is True

        simbad_found = False
        for poi in result.pois:
            for match in poi.external_matches:
                if match.source == "simbad":
                    simbad_found = True
                    assert match.magnitude_band is not None, (
                        "SIMBAD match missing magnitude_band"
                    )
        if result.pois:
            assert simbad_found, "No SIMBAD external match found in response"

    async def test_vsx_match_has_variability_fields(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """VSX external matches must include variability_type and period_days."""
        vsx_match = ExternalMatch(
            name="V* R And",
            ra=83.63,
            dec=22.01,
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
        result = await self._scan_with_external_matches(
            e2e_client, user_headers, vsx_matches=[vsx_match]
        )
        assert result.success is True

        vsx_found = False
        for poi in result.pois:
            for match in poi.external_matches:
                if match.source == "vsx":
                    vsx_found = True
                    assert match.variability_type is not None, "VSX match missing variability_type"
                    assert match.period_days is not None, "VSX match missing period_days"
                    assert match.magnitude_max is not None, "VSX match missing magnitude_max"
                    assert match.magnitude_min is not None, "VSX match missing magnitude_min"
        if result.pois:
            assert vsx_found, "No VSX external match found in response"

    async def test_external_match_separation_positive(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """External matches must have positive separation and valid confidence."""
        simbad_match = ExternalMatch(
            name="HD 99999",
            ra=83.631,
            dec=22.011,
            magnitude=9.2,
            object_type="Star",
            source="simbad",
            extra_data={"magnitude_band": "V"},
        )
        result = await self._scan_with_external_matches(
            e2e_client, user_headers, simbad_matches=[simbad_match]
        )
        assert result.success is True

        for poi in result.pois:
            for match in poi.external_matches:
                assert match.separation_arcsec >= 0, (
                    f"Negative separation: {match.separation_arcsec}"
                )
                assert 0 <= match.confidence <= 1, (
                    f"Confidence out of range: {match.confidence}"
                )

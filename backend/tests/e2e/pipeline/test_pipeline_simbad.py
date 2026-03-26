"""Pipeline e2e: SIMBAD -> Redis -> Cosmic Queries / Discovery Engine."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.shared.data_sources.vizier import VizierSource
from backend.shared.external_catalogs.base import CatalogError
from backend.shared.external_catalogs.simbad import SimbadCatalogSource

if TYPE_CHECKING:
    from httpx import AsyncClient

    from backend.shared.cache import RedisCache

pytestmark = pytest.mark.e2e

CQ_PREFIX = "/api/v1/modules/cosmic-queries"
DE_PREFIX = "/api/v1/modules/discovery-engine"


def _make_gaia_dataframe(n_rows: int = 5) -> pd.DataFrame:
    """Minimal Gaia DataFrame for discovery scan."""
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "source_id": [f"GAIA-{i}" for i in range(n_rows)],
            "ra": 10.6847 + rng.uniform(-0.05, 0.05, n_rows),
            "dec": 41.2687 + rng.uniform(-0.05, 0.05, n_rows),
            "phot_g_mean_mag": rng.uniform(14, 20, n_rows),
            "parallax": rng.uniform(0.1, 5, n_rows),
        }
    )


# ---------------------------------------------------------------------------
# TestSimbadResolvePipeline
# ---------------------------------------------------------------------------


class TestSimbadResolvePipeline:
    """Verify SIMBAD name resolution through Cosmic Queries /resolve."""

    async def test_resolve_name_happy(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        mock_resolve = {"name": "M31", "ra": 10.6847, "dec": 41.2687}

        with patch.object(
            VizierSource,
            "resolve_object_name",
            new_callable=AsyncMock,
            return_value=mock_resolve,
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/resolve/M31",
                headers=user_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert "name" in data or "object_name" in data
        assert isinstance(data.get("ra"), (int, float))
        assert isinstance(data.get("dec"), (int, float))

    async def test_resolve_unknown_404(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        with patch.object(
            VizierSource,
            "resolve_object_name",
            new_callable=AsyncMock,
            return_value=None,
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/resolve/NONEXISTENT_XYZ_12345",
                headers=user_headers,
            )

        assert resp.status_code == 404

    async def test_resolve_network_error_returns_503(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """SimbadError inherits ServiceUnavailableError -> AetharisError handler returns 503."""
        from backend.shared.data_sources.vizier import SimbadError

        with patch.object(
            VizierSource,
            "resolve_object_name",
            new_callable=AsyncMock,
            side_effect=SimbadError("SIMBAD service unavailable: Connection refused"),
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/resolve/M31",
                headers=user_headers,
            )

        assert resp.status_code == 503
        assert "SIMBAD" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# TestSimbadDiscoveryPipeline
# ---------------------------------------------------------------------------


class TestSimbadDiscoveryPipeline:
    """Verify SIMBAD integration in Discovery Engine scan."""

    async def test_scan_resolves_target_via_simbad(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        mock_resolve = {"name": "M31", "ra": 10.6847, "dec": 41.2687}
        mock_df = _make_gaia_dataframe(5)

        with (
            patch.object(
                VizierSource,
                "resolve_object_name",
                new_callable=AsyncMock,
                return_value=mock_resolve,
            ),
            patch.object(
                VizierSource, "query_catalog", new_callable=AsyncMock, return_value=mock_df
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1},
                headers=user_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data.get("success") is True or "pois_found" in data or "sources_scanned" in data


# ---------------------------------------------------------------------------
# TestSimbadSilentSwallow -- audit [SM-4] / [SM-5]
# ---------------------------------------------------------------------------


class TestSimbadSilentSwallow:
    """Document and test silent exception swallowing in SIMBAD adapter.

    SM-4: query_region catches non-network exceptions and returns []
    SM-5: search_by_name catches ALL exceptions and returns None
    """

    async def test_search_by_name_attribute_error_propagates(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """SM-5 fix: Non-network exceptions in search_by_name now propagate."""
        source = SimbadCatalogSource(pipeline_cache)

        with (
            patch.object(
                source,
                "_do_search_by_name",
                new_callable=AsyncMock,
                side_effect=AttributeError("unexpected attribute error"),
            ),
            pytest.raises(AttributeError, match="unexpected attribute error"),
        ):
            await source.search_by_name("Test Object")

    async def test_query_region_attribute_error_propagates(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """SM-4 fix: Non-network exceptions in query_region now propagate."""
        source = SimbadCatalogSource(pipeline_cache)

        with (
            patch.object(
                source,
                "_do_query_region",
                new_callable=AsyncMock,
                side_effect=AttributeError("unexpected attribute error"),
            ),
            pytest.raises(AttributeError, match="unexpected attribute error"),
        ):
            await source.query_region(83.63, 22.01)

    async def test_query_region_network_error_no_stale_raises(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """Network error with no stale cache raises CatalogError."""
        source = SimbadCatalogSource(pipeline_cache)

        with (
            patch.object(
                source,
                "_do_query_region",
                new_callable=AsyncMock,
                side_effect=ConnectionError("Connection refused"),
            ),
            pytest.raises(CatalogError),
        ):
            await source.query_region(83.63, 22.01)


# ---------------------------------------------------------------------------
# Discovery Engine degradation when SIMBAD is down
# ---------------------------------------------------------------------------


class TestSimbadDiscoveryDegradation:
    """Verify Discovery Engine degrades gracefully when SIMBAD is unavailable."""

    async def test_simbad_down_during_scan_degrades_gracefully(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Scan with match_external=True succeeds even if SIMBAD query_region fails."""
        gaia_df = _make_gaia_dataframe(3)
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
                side_effect=CatalogError("SIMBAD service unavailable"),
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1, "match_external": True},
                headers=user_headers,
            )
        assert resp.status_code == 200

    async def test_scan_with_ra_dec_bypasses_resolve(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Scan with explicit ra/dec succeeds even if SIMBAD resolve is down."""
        gaia_df = _make_gaia_dataframe(3)
        with (
            patch.object(
                VizierSource,
                "resolve_object_name",
                new_callable=AsyncMock,
                side_effect=Exception("SIMBAD totally down"),
            ),
            patch.object(
                VizierSource, "query_catalog", new_callable=AsyncMock, return_value=gaia_df
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"ra": 10.6847, "dec": 41.2687, "radius_deg": 0.1},
                headers=user_headers,
            )
        assert resp.status_code == 200

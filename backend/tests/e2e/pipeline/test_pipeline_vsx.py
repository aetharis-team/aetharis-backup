"""Pipeline e2e: VSX -> Redis -> Discovery Engine."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.shared.data_sources.vizier import VizierSource
from backend.shared.external_catalogs.base import CatalogError, ExternalMatch
from backend.shared.external_catalogs.simbad import SimbadCatalogSource
from backend.shared.external_catalogs.vsx import VSXCatalogSource

if TYPE_CHECKING:
    from httpx import AsyncClient

    from backend.shared.cache import RedisCache

pytestmark = pytest.mark.e2e

DE_PREFIX = "/api/v1/modules/discovery-engine"


def _make_vsx_table() -> MagicMock:
    """Create a mock astropy TableList result for VSX query_region."""
    row = MagicMock()
    row.__getitem__ = MagicMock(
        side_effect=lambda key: {
            "OID": "12345",
            "RAJ2000": 6.123,
            "DEJ2000": 38.951,
            "Name": "R And",
            "Type": "Mira",
            "max": 5.8,
            "min": 14.9,
            "Period": 409.33,
        }[key]
    )

    table = MagicMock()
    table.__len__ = MagicMock(return_value=1)
    table.__iter__ = MagicMock(return_value=iter([row]))
    table.columns = ["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"]

    # query_region returns a TableList -- index [0] gives the table
    table_list = MagicMock()
    table_list.__len__ = MagicMock(return_value=1)
    table_list.__getitem__ = MagicMock(return_value=table)

    return table_list


def _make_vsx_constraint_table() -> MagicMock:
    """Create a mock astropy TableList for VSX query_constraints (search_by_name)."""
    return _make_vsx_table()


# ---------------------------------------------------------------------------
# TestVSXPipeline
# ---------------------------------------------------------------------------


class TestVSXPipeline:
    """Verify VSX data flow through Discovery Engine."""

    async def test_query_region_returns_variable_stars(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        source = VSXCatalogSource(pipeline_cache)

        with patch("backend.shared.external_catalogs.vsx.Vizier") as mock_vizier_cls:
            mock_instance = MagicMock()
            mock_instance.query_region.return_value = _make_vsx_table()
            mock_vizier_cls.return_value = mock_instance

            result = await source.query_region(6.123, 38.951, radius_deg=0.05)

        assert len(result) > 0
        for match in result:
            assert isinstance(match, ExternalMatch)
            assert match.source == "vsx"
            assert match.object_type == "Variable Star"
            assert match.extra_data is not None
            assert "variability_type" in match.extra_data

    async def test_search_by_name(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        source = VSXCatalogSource(pipeline_cache)

        with patch("backend.shared.external_catalogs.vsx.Vizier") as mock_vizier_cls:
            mock_instance = MagicMock()
            mock_instance.query_constraints.return_value = _make_vsx_constraint_table()
            mock_vizier_cls.return_value = mock_instance

            result = await source.search_by_name("R And")

        assert result is not None
        assert isinstance(result, ExternalMatch)
        assert result.name == "R And"
        assert result.source == "vsx"

    async def test_scan_with_external_matching_includes_vsx(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Discovery Engine scan with match_external=True should invoke VSX."""
        mock_resolve = {"name": "M31", "ra": 10.6847, "dec": 41.2687}
        rng = np.random.default_rng(42)
        mock_df = pd.DataFrame(
            {
                "source_id": [f"GAIA-{i}" for i in range(3)],
                "ra": 10.6847 + rng.uniform(-0.05, 0.05, 3),
                "dec": 41.2687 + rng.uniform(-0.05, 0.05, 3),
                "phot_g_mean_mag": rng.uniform(14, 20, 3),
                "parallax": rng.uniform(0.1, 5, 3),
            }
        )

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
            patch.object(VSXCatalogSource, "query_region", new_callable=AsyncMock, return_value=[]),
            patch(
                "backend.shared.external_catalogs.simbad.SimbadCatalogSource.query_region",
                new_callable=AsyncMock,
                return_value=[],
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1, "match_external": True},
                headers=user_headers,
            )

        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# TestVSXSilentSwallow -- audit [VX-4]
# ---------------------------------------------------------------------------


class TestVSXSilentSwallow:
    """Document and test silent exception swallowing in VSX adapter.

    VX-4: All exceptions in query_region are caught and return [].
    """

    async def test_query_region_type_error_propagates(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """VX-4 fix: Non-network exceptions in query_region propagate instead of being swallowed."""
        source = VSXCatalogSource(pipeline_cache)

        with (
            patch.object(
                source,
                "_do_query_region",
                new_callable=AsyncMock,
                side_effect=TypeError("unexpected type error"),
            ),
            pytest.raises(TypeError, match="unexpected type error"),
        ):
            await source.query_region(83.63, 22.01)

    async def test_query_region_error_with_stale_returns_stale(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """When query_region fails but stale cache exists, return stale."""
        # Pre-populate cache with stale data
        stale_matches = [
            ExternalMatch(
                name="STALE-VAR",
                ra=83.63,
                dec=22.01,
                magnitude=12.5,
                object_type="Variable Star",
                source="vsx",
            ).to_dict()
        ]
        key = "region:83.63:22.01:0.05:100"
        await pipeline_cache.set("vsx", key, stale_matches, ttl=1)

        # Expire logically
        raw_key = f"aetharis:vsx:{key}"
        raw = await pipeline_cache._redis.get(raw_key)
        assert raw is not None
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await pipeline_cache._redis.set(raw_key, json.dumps(payload))

        source = VSXCatalogSource(pipeline_cache)

        with patch.object(
            source,
            "_do_query_region",
            new_callable=AsyncMock,
            side_effect=ConnectionError("VSX connection refused"),
        ):
            result = await source.query_region(83.63, 22.01)

        assert len(result) == 1
        assert result[0].name == "STALE-VAR"

    async def test_query_region_network_error_no_stale_raises_catalog_error(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """VX-4 fix: Network error without stale cache raises CatalogError."""
        source = VSXCatalogSource(pipeline_cache)

        with (
            patch.object(
                source,
                "_do_query_region",
                new_callable=AsyncMock,
                side_effect=ConnectionError("VSX connection refused"),
            ),
            pytest.raises(CatalogError, match="VSX service unavailable"),
        ):
            await source.query_region(83.63, 22.01)

    async def test_search_by_name_type_error_propagates(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """VX-4 fix: Non-network exceptions in search_by_name propagate."""
        source = VSXCatalogSource(pipeline_cache)

        with (
            patch.object(
                source,
                "_do_search_by_name",
                new_callable=AsyncMock,
                side_effect=AttributeError("bad attribute"),
            ),
            pytest.raises(AttributeError, match="bad attribute"),
        ):
            await source.search_by_name("R And")


# ---------------------------------------------------------------------------
# Discovery Engine degradation when VSX is down
# ---------------------------------------------------------------------------


class TestVSXDiscoveryDegradation:
    """Verify Discovery Engine degrades gracefully when VSX is unavailable."""

    async def test_vsx_down_during_scan_degrades_gracefully(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Scan succeeds even if VSX query_region fails."""
        gaia_df = pd.DataFrame(
            {
                "source_id": [f"GAIA-{i}" for i in range(3)],
                "ra": [10.685, 10.686, 10.687],
                "dec": [41.269, 41.270, 41.271],
                "phot_g_mean_mag": [15.0, 16.0, 17.0],
                "parallax": [1.0, 2.0, 3.0],
                "catalog": ["gaia", "gaia", "gaia"],
            }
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
                VSXCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                side_effect=CatalogError("VSX service unavailable"),
            ),
            patch.object(
                SimbadCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                return_value=[],
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1, "match_external": True},
                headers=user_headers,
            )
        assert resp.status_code == 200

    async def test_both_external_sources_down_scan_succeeds(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """Scan succeeds even if both SIMBAD and VSX are down."""
        gaia_df = pd.DataFrame(
            {
                "source_id": [f"GAIA-{i}" for i in range(3)],
                "ra": [10.685, 10.686, 10.687],
                "dec": [41.269, 41.270, 41.271],
                "phot_g_mean_mag": [15.0, 16.0, 17.0],
                "parallax": [1.0, 2.0, 3.0],
                "catalog": ["gaia", "gaia", "gaia"],
            }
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
                side_effect=CatalogError("SIMBAD service unavailable"),
            ),
            patch.object(
                VSXCatalogSource,
                "query_region",
                new_callable=AsyncMock,
                side_effect=CatalogError("VSX service unavailable"),
            ),
        ):
            resp = await e2e_client.post(
                f"{DE_PREFIX}/scan",
                json={"target": "M31", "radius_deg": 0.1, "match_external": True},
                headers=user_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("success") is True

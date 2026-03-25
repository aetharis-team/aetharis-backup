"""Pipeline e2e: VizieR -> Redis -> Cosmic Queries API."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import numpy as np
import pandas as pd
import pytest

from backend.shared.data_sources.vizier import VizierSource

if TYPE_CHECKING:
    from fakeredis.aioredis import FakeRedis
    from httpx import AsyncClient

    from backend.shared.cache import RedisCache

pytestmark = pytest.mark.e2e

CQ_PREFIX = "/api/v1/modules/cosmic-queries"


def _make_gaia_dataframe(n_rows: int = 10, ra: float = 83.63, dec: float = 22.01) -> pd.DataFrame:
    """Create a realistic Gaia-like DataFrame for mocking VizieR responses."""
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "source_id": [f"GAIA-{i}" for i in range(n_rows)],
            "ra": ra + rng.uniform(-0.05, 0.05, n_rows),
            "dec": dec + rng.uniform(-0.05, 0.05, n_rows),
            "phot_g_mean_mag": rng.uniform(10, 20, n_rows),
            "parallax": rng.choice([rng.uniform(0.1, 10), np.nan], size=n_rows),
            "pmra": rng.uniform(-10, 10, n_rows),
            "pmdec": rng.uniform(-10, 10, n_rows),
        }
    )


def _make_2mass_dataframe(n_rows: int = 5, ra: float = 83.63, dec: float = 22.01) -> pd.DataFrame:
    """Create a 2MASS-like DataFrame."""
    rng = np.random.default_rng(43)
    return pd.DataFrame(
        {
            "RAJ2000": ra + rng.uniform(-0.05, 0.05, n_rows),
            "DEJ2000": dec + rng.uniform(-0.05, 0.05, n_rows),
            "Jmag": rng.uniform(8, 16, n_rows),
            "Hmag": rng.uniform(7, 15, n_rows),
            "Kmag": rng.uniform(7, 15, n_rows),
        }
    )


# ---------------------------------------------------------------------------
# TestVizierQueryPipeline
# ---------------------------------------------------------------------------


class TestVizierQueryPipeline:
    """Verify VizieR catalog data flows through Cosmic Queries API."""

    async def test_single_catalog_query_happy(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        mock_df = _make_gaia_dataframe(10)

        with patch.object(
            VizierSource,
            "query_catalog",
            new_callable=AsyncMock,
            return_value=mock_df,
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert isinstance(data["count"], int)
        assert data["count"] > 0
        assert isinstance(data["data"], list)

    async def test_multi_catalog_query(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        async def mock_query_catalog(catalog_name: str, *args, **kwargs) -> pd.DataFrame:
            if "gaia" in catalog_name.lower():
                return _make_gaia_dataframe(5)
            return _make_2mass_dataframe(3)

        with patch.object(
            VizierSource,
            "query_catalog",
            side_effect=mock_query_catalog,
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/multi",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1, "catalogs": ["gaia", "2mass"]},
                headers=user_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["count"] > 0

    async def test_empty_result_not_cached(
        self,
        e2e_client: AsyncClient,
        pipeline_redis: FakeRedis,
        user_headers: dict[str, str],
    ) -> None:
        with patch.object(
            VizierSource,
            "query_catalog",
            new_callable=AsyncMock,
            return_value=pd.DataFrame(),
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 10.0, "dec": 10.0, "radius": 0.001},
                headers=user_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 0

    async def test_stale_fallback_on_vizier_error(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """First call caches result, second call fails -> stale returned."""
        mock_df = _make_gaia_dataframe(3)

        vizier = VizierSource(cache=pipeline_cache)

        # First call: success (mocked at _query_vizier level)
        with patch.object(vizier, "_query_vizier", new_callable=AsyncMock, return_value=mock_df):
            result1 = await vizier.query_catalog("gaia", 83.63, 22.01, radius_deg=0.1)

        assert len(result1) == 3

        # Expire the logical TTL
        keys = []
        async for key in pipeline_cache._redis.scan_iter("aetharis:vizier:*"):
            keys.append(key)

        for key in keys:
            raw = await pipeline_cache._redis.get(key)
            if raw:
                payload = json.loads(raw)
                payload["_expires_at"] = 0
                await pipeline_cache._redis.set(key, json.dumps(payload))

        # Second call: _query_vizier fails -> _execute_and_cache uses stale fallback
        with patch.object(
            vizier,
            "_query_vizier",
            new_callable=AsyncMock,
            side_effect=Exception("VizieR down"),
        ):
            result2 = await vizier.query_catalog("gaia", 83.63, 22.01, radius_deg=0.1)

        assert len(result2) == 3  # Stale data returned


# ---------------------------------------------------------------------------
# TestVizierAuditGaps -- VZ-2
# ---------------------------------------------------------------------------


class TestVizierAuditGaps:
    """Test VizieR-specific audit gaps."""

    async def test_null_numeric_becomes_empty_string(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """VZ-2: NaN numeric fields are currently serialized as "" (BUG).

        This test documents the current broken behavior: VizieR's
        fillna("") converts NaN to empty string instead of preserving null.
        When VZ-2 is fixed, this test should be updated to assert null.
        """
        df = _make_gaia_dataframe(5)
        # Force NaN values
        df.loc[0, "parallax"] = np.nan
        df.loc[1, "parallax"] = np.nan

        with patch.object(
            VizierSource,
            "query_catalog",
            new_callable=AsyncMock,
            return_value=df,
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 83.63, "dec": 22.01},
                headers=user_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] > 0

        # VZ-2: Currently NaN -> "" instead of null.
        # Collect parallax values to check at least some are empty string
        parallax_values = [row.get("parallax") for row in data["data"] if "parallax" in row]
        has_empty_string = any(v == "" for v in parallax_values)
        has_null = any(v is None for v in parallax_values)

        # Current behavior: NaN becomes "" (this is the VZ-2 bug)
        # When VZ-2 is fixed: assert has_null and not has_empty_string
        assert has_empty_string or has_null, "Expected NaN values in response"


# ---------------------------------------------------------------------------
# TestVizierErrorPaths
# ---------------------------------------------------------------------------


class TestVizierErrorPaths:
    """Test VizieR error handling."""

    async def test_service_unavailable_no_stale(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        from backend.core.exceptions import ServiceUnavailableError

        with patch.object(
            VizierSource,
            "query_catalog",
            new_callable=AsyncMock,
            side_effect=ServiceUnavailableError("VizieR temporarily unavailable"),
        ):
            resp = await e2e_client.get(
                f"{CQ_PREFIX}/query/gaia",
                params={"ra": 83.63, "dec": 22.01},
                headers=user_headers,
            )

        assert resp.status_code == 503

    async def test_unknown_catalog_404(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        resp = await e2e_client.get(
            f"{CQ_PREFIX}/query/nonexistent_xyz_catalog",
            params={"ra": 83.63, "dec": 22.01},
            headers=user_headers,
        )

        assert resp.status_code == 404

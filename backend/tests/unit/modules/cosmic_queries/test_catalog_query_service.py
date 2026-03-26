"""Tests for CatalogQueryService.crossmatch column filtering (GH-487)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import numpy as np
import pandas as pd
import pytest
from fakeredis.aioredis import FakeRedis

from backend.modules.cosmic_queries.catalog_query_service import CatalogQueryService
from backend.shared.cache import RedisCache
from backend.shared.data_sources.vizier_catalogs import CATALOG_CONFIGS

pytestmark = pytest.mark.unit


def _make_gaia_df(n: int = 3) -> pd.DataFrame:
    """Create a minimal Gaia base DataFrame."""
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "source_id": [f"gaia_{i}" for i in range(n)],
            "ra": 180.0 + rng.normal(0, 0.001, n),
            "dec": 45.0 + rng.normal(0, 0.001, n),
            "phot_g_mean_mag": 14.0 + rng.normal(0, 0.5, n),
            "phot_bp_mean_mag": 14.5 + rng.normal(0, 0.5, n),
            "phot_rp_mean_mag": 13.5 + rng.normal(0, 0.5, n),
            "bp_rp": 1.0 + rng.normal(0, 0.1, n),
            "catalog": "gaia",
        }
    )


def _make_2mass_df(gaia_df: pd.DataFrame) -> pd.DataFrame:
    """Create a 2MASS DataFrame with positions close to Gaia sources."""
    n = len(gaia_df)
    rng = np.random.default_rng(43)
    return pd.DataFrame(
        {
            "ra": gaia_df["ra"].values + rng.normal(0, 0.00001, n),
            "dec": gaia_df["dec"].values + rng.normal(0, 0.00001, n),
            "tmass_id": [f"J{i:016d}" for i in range(n)],
            "j_mag": 13.0 + rng.normal(0, 0.5, n),
            "j_mag_err": np.full(n, 0.03),
            "h_mag": 12.5 + rng.normal(0, 0.5, n),
            "h_mag_err": np.full(n, 0.03),
            "k_mag": 12.0 + rng.normal(0, 0.5, n),
            "k_mag_err": np.full(n, 0.03),
            "catalog": "2mass",
        }
    )


def _catalog_side_effect(
    catalog_map: dict[str, pd.DataFrame],
) -> object:
    """Return an async side_effect that dispatches by catalog name."""

    async def _side_effect(cat: str, *_args: object, **_kwargs: object) -> pd.DataFrame:
        return catalog_map.get(cat, pd.DataFrame())

    return _side_effect


@pytest.fixture
async def service():
    """CatalogQueryService with a mocked VizierSource."""
    redis = FakeRedis()
    cache = RedisCache(redis=redis, prefix="test")
    vizier = AsyncMock()
    svc = CatalogQueryService(vizier=vizier, cache=cache)
    yield svc, vizier
    await redis.aclose()


class TestCrossmatchColumnFiltering:
    """GH-487: include_all_columns controls which secondary columns are kept."""

    async def test_default_filters_columns(self, service) -> None:
        """Default (include_all_columns=False) keeps only crossmatch_columns."""
        svc, vizier = service
        gaia_df = _make_gaia_df()
        tmass_df = _make_2mass_df(gaia_df)

        vizier.query_catalog = AsyncMock(
            side_effect=_catalog_side_effect({"gaia": gaia_df, "2mass": tmass_df}),
        )

        result = await svc.crossmatch(
            ra=180.0,
            dec=45.0,
            include_2mass=True,
            include_all_columns=False,
        )

        data = result["data"]
        assert len(data) > 0

        expected_cols = set(CATALOG_CONFIGS["2mass"]["crossmatch_columns"])
        first_row_keys = set(data[0].keys())

        # All crossmatch_columns should be present
        for col in expected_cols:
            assert col in first_row_keys, f"Expected column '{col}' missing"

        # Collision columns should NOT be present
        assert "ra_2mass" not in first_row_keys
        assert "dec_2mass" not in first_row_keys
        assert "catalog_2mass" not in first_row_keys

    async def test_include_all_columns_keeps_everything(self, service) -> None:
        """include_all_columns=True keeps all secondary columns."""
        svc, vizier = service
        gaia_df = _make_gaia_df()
        tmass_df = _make_2mass_df(gaia_df)

        vizier.query_catalog = AsyncMock(
            side_effect=_catalog_side_effect({"gaia": gaia_df, "2mass": tmass_df}),
        )

        result = await svc.crossmatch(
            ra=180.0,
            dec=45.0,
            include_2mass=True,
            include_all_columns=True,
        )

        data = result["data"]
        assert len(data) > 0

        first_row_keys = set(data[0].keys())

        # All columns including collision columns should be present
        assert "tmass_id" in first_row_keys
        assert "j_mag" in first_row_keys
        assert "h_mag" in first_row_keys
        assert "k_mag" in first_row_keys
        assert "ra_2mass" in first_row_keys
        assert "dec_2mass" in first_row_keys
        assert "catalog_2mass" in first_row_keys

    async def test_distance_columns_always_present(self, service) -> None:
        """xmatch_dist columns are present regardless of include_all_columns."""
        svc, vizier = service
        gaia_df = _make_gaia_df()
        tmass_df = _make_2mass_df(gaia_df)

        vizier.query_catalog = AsyncMock(
            side_effect=_catalog_side_effect({"gaia": gaia_df, "2mass": tmass_df}),
        )

        result = await svc.crossmatch(
            ra=180.0,
            dec=45.0,
            include_2mass=True,
            include_all_columns=False,
        )

        first_row_keys = set(result["data"][0].keys())
        assert "xmatch_dist_2mass_arcsec" in first_row_keys
        assert "xmatch_dist_arcsec" in first_row_keys

    async def test_gaia_base_columns_unaffected(self, service) -> None:
        """Gaia (df1) columns are never filtered by keep_columns."""
        svc, vizier = service
        gaia_df = _make_gaia_df()
        tmass_df = _make_2mass_df(gaia_df)

        vizier.query_catalog = AsyncMock(
            side_effect=_catalog_side_effect({"gaia": gaia_df, "2mass": tmass_df}),
        )

        result = await svc.crossmatch(
            ra=180.0,
            dec=45.0,
            include_2mass=True,
            include_all_columns=False,
        )

        first_row_keys = set(result["data"][0].keys())
        assert "source_id" in first_row_keys
        assert "ra" in first_row_keys
        assert "dec" in first_row_keys
        assert "phot_g_mean_mag" in first_row_keys
        assert "catalog" in first_row_keys

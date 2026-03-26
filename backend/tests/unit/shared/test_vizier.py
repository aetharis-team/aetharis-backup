"""Tests for VizieR data source (backend.shared.data_sources.vizier)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.data_sources.vizier import (
    _CATALOG_CONFIG_HASHES,
    SimbadError,
    VizierSource,
    _generate_mock_data,
    crossmatch_catalogs,
)
from backend.shared.data_sources.vizier_catalogs import (
    CATALOG_CONFIGS,
    CATALOG_INFO,
    CATALOGS,
    ColumnMeta,
    get_available_catalogs,
)

pytestmark = pytest.mark.unit


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="aetharis")


@pytest.fixture
def vizier(cache: RedisCache) -> VizierSource:
    return VizierSource(cache=cache)


# -- Helpers ------------------------------------------------------------------


def _make_vizier_result(columns_data: dict) -> list:
    """Build a mock Vizier query_region return value (list of one table)."""
    df = pd.DataFrame(columns_data)
    mock_table = MagicMock()
    mock_table.to_pandas.return_value = df
    return [mock_table]


# -- Catalog config -----------------------------------------------------------


class TestCatalogConfig:
    def test_catalogs_dict_has_gaia(self):
        assert "gaia" in CATALOGS
        assert CATALOGS["gaia"] == "I/355/gaiadr3"

    def test_catalog_info_matches_catalogs(self):
        for key in ["gaia", "2mass", "sdss", "allwise"]:
            assert key in CATALOG_INFO
            assert hasattr(CATALOG_INFO[key], "name")

    def test_get_available_catalogs(self):
        assert get_available_catalogs() is CATALOG_INFO

    def test_all_catalogs_have_columns_metadata(self):
        for key, info in CATALOG_INFO.items():
            assert isinstance(info.columns, dict), f"{key} missing columns"
            assert len(info.columns) > 0, f"{key} has empty columns"

    def test_column_meta_fields(self):
        gaia = CATALOG_INFO["gaia"]
        ra_meta = gaia.columns["ra"]
        assert isinstance(ra_meta, ColumnMeta)
        assert ra_meta.ucd == "pos.eq.ra;meta.main"
        assert ra_meta.unit == "deg"
        assert ra_meta.dtype == "float"
        assert ra_meta.description != ""

    def test_column_meta_covers_renamed_columns(self):
        for key, config in CATALOG_CONFIGS.items():
            info = CATALOG_INFO[key]
            renamed_cols = set(config["rename"].values())
            documented_cols = set(info.columns.keys())
            # ra/dec derived for hipparcos -- not in rename but in columns
            if key == "hipparcos":
                renamed_cols.update({"ra", "dec"})
                renamed_cols.discard("ra_hms")
                renamed_cols.discard("dec_dms")
            missing = renamed_cols - documented_cols
            assert not missing, f"{key}: columns metadata missing for {missing}"

    def test_gaia_ucds_match_ivoa(self):
        gaia = CATALOG_INFO["gaia"]
        assert gaia.columns["parallax"].ucd == "pos.parallax.trig"
        assert gaia.columns["pmra"].ucd == "pos.pm;pos.eq.ra"
        assert gaia.columns["pmdec"].ucd == "pos.pm;pos.eq.dec"
        assert gaia.columns["phot_g_mean_mag"].ucd == "phot.mag;em.opt"
        assert gaia.columns["bp_rp"].ucd == "phot.color"
        assert gaia.columns["teff_gspphot"].ucd == "phys.temperature.effective"
        assert gaia.columns["radial_velocity"].ucd == "spect.dopplerVeloc.opt"

    def test_2mass_ucds(self):
        tmass = CATALOG_INFO["2mass"]
        assert tmass.columns["j_mag"].ucd == "phot.mag;em.IR.J"
        assert tmass.columns["h_mag"].ucd == "phot.mag;em.IR.H"
        assert tmass.columns["k_mag"].ucd == "phot.mag;em.IR.K"

    def test_catalog_info_serialization(self):
        gaia = CATALOG_INFO["gaia"]
        data = gaia.model_dump()
        assert "columns" in data
        assert "ra" in data["columns"]
        assert data["columns"]["ra"]["ucd"] == "pos.eq.ra;meta.main"


# -- Cache hit/miss -----------------------------------------------------------


class TestCacheHitMiss:
    async def test_cache_hit_returns_cached_data(self, vizier: VizierSource) -> None:
        cached = [{"source_id": "12345", "ra": 180.0, "dec": 45.0, "phot_g_mean_mag": 15.0}]
        gaia_hash = _CATALOG_CONFIG_HASHES["gaia"]
        await vizier._cache.set("vizier", f"gaia:180.0:45.0:0.1:1000:{gaia_hash}", cached, ttl=3600)

        with patch.object(vizier, "_query_vizier") as mock_q:
            result = await vizier.query_catalog("gaia", 180.0, 45.0, 0.1, 1000)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 1
        mock_q.assert_not_called()

    async def test_cache_miss_calls_vizier(self, vizier: VizierSource) -> None:
        with patch.object(vizier, "_query_vizier") as mock_q:
            mock_q.return_value = pd.DataFrame({"ra": [180.0], "dec": [45.0]})
            result = await vizier.query_catalog("gaia", 180.0, 45.0)
        assert not result.empty
        mock_q.assert_called_once()


# -- Query functions via Vizier (cache miss path) ----------------------------


class TestQueryGaia:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_gaia_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "Source": [123],
                "RA_ICRS": [180.0],
                "DE_ICRS": [45.0],
                "Plx": [1.2],
                "e_Plx": [0.1],
                "pmRA": [-3.5],
                "pmDE": [2.1],
                "Gmag": [14.5],
                "BPmag": [15.0],
                "RPmag": [13.8],
                "BP-RP": [1.2],
                "RV": [10.0],
                "Teff": [5800],
                "logg": [4.4],
            }
        )
        result = await vizier.query_catalog("gaia", 180.0, 45.0, 0.1, 100)
        assert "source_id" in result.columns
        assert "ra" in result.columns
        assert result.iloc[0]["catalog"] == "gaia"

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_gaia_empty(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = []
        result = await vizier.query_catalog("gaia", 180.0, 45.0)
        assert result.empty


class TestQuery2mass:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_2mass_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "RAJ2000": [180.0],
                "DEJ2000": [45.0],
                "Jmag": [13.5],
                "e_Jmag": [0.03],
                "Hmag": [12.8],
                "e_Hmag": [0.03],
                "Kmag": [12.5],
                "e_Kmag": [0.03],
                "2MASS": ["J12000000+4500000"],
            }
        )
        result = await vizier.query_catalog("2mass", 180.0, 45.0)
        assert "j_mag" in result.columns
        assert "tmass_id" in result.columns
        assert result.iloc[0]["catalog"] == "2mass"


class TestQuerySdss:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_sdss_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "RA_ICRS": [180.0],
                "DE_ICRS": [45.0],
                "umag": [18.0],
                "gmag": [17.0],
                "rmag": [16.5],
                "imag": [16.0],
                "zmag": [15.8],
                "e_umag": [0.05],
                "e_gmag": [0.03],
                "e_rmag": [0.02],
                "e_imag": [0.02],
                "e_zmag": [0.03],
                "objID": [1237648720693755904],
            }
        )
        result = await vizier.query_catalog("sdss", 180.0, 45.0)
        assert "sdss_g" in result.columns
        assert result.iloc[0]["catalog"] == "sdss"


class TestQueryAllwise:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_allwise_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "AllWISE": ["J120000.00+450000.0"],
                "RAJ2000": [180.0],
                "DEJ2000": [45.0],
                "W1mag": [12.0],
                "e_W1mag": [0.02],
                "W2mag": [11.8],
                "e_W2mag": [0.02],
                "W3mag": [11.5],
                "e_W3mag": [0.05],
                "W4mag": [9.0],
                "e_W4mag": [0.1],
                "Jmag": [13.5],
                "Hmag": [12.8],
                "Kmag": [12.5],
            }
        )
        result = await vizier.query_catalog("allwise", 180.0, 45.0)
        assert "allwise_id" in result.columns
        assert "w1_mag" in result.columns
        assert result.iloc[0]["catalog"] == "allwise"


class TestQueryPanstarrs:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_panstarrs_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "objID": [12345],
                "RAJ2000": [180.0],
                "DEJ2000": [45.0],
                "gmag": [17.0],
                "e_gmag": [0.01],
                "rmag": [16.5],
                "e_rmag": [0.01],
                "imag": [16.0],
                "e_imag": [0.01],
                "zmag": [15.8],
                "e_zmag": [0.02],
                "ymag": [15.5],
                "e_ymag": [0.02],
            }
        )
        result = await vizier.query_catalog("panstarrs", 180.0, 45.0)
        assert "ps1_id" in result.columns
        assert result.iloc[0]["catalog"] == "panstarrs"


class TestQueryGalex:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_galex_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "objID": [67890],
                "RAJ2000": [180.0],
                "DEJ2000": [45.0],
                "FUVmag": [20.0],
                "e_FUVmag": [0.1],
                "NUVmag": [19.5],
                "e_NUVmag": [0.08],
            }
        )
        result = await vizier.query_catalog("galex", 180.0, 45.0)
        assert "fuv_mag" in result.columns
        assert result.iloc[0]["catalog"] == "galex"


class TestQueryApass:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_apass_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "recno": [1],
                "RAJ2000": [180.0],
                "DEJ2000": [45.0],
                "Bmag": [15.0],
                "e_Bmag": [0.02],
                "Vmag": [14.5],
                "e_Vmag": [0.02],
                "g'mag": [14.8],
                "e_g'mag": [0.02],
                "r'mag": [14.3],
                "e_r'mag": [0.02],
                "i'mag": [14.0],
                "e_i'mag": [0.02],
            }
        )
        result = await vizier.query_catalog("apass", 180.0, 45.0)
        assert "apass_b" in result.columns
        assert result.iloc[0]["catalog"] == "apass"


class TestQueryHipparcos:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_hipparcos_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "HIP": [12345],
                "RAhms": ["12 00 00.0"],
                "DEdms": ["+45 00 00"],
                "RArad": [np.radians(180.0)],
                "DErad": [np.radians(45.0)],
                "Vmag": [7.5],
                "Plx": [10.0],
                "e_Plx": [0.5],
                "pmRA": [-3.5],
                "pmDE": [2.1],
                "B-V": [0.65],
                "SpType": ["G2V"],
            }
        )
        result = await vizier.query_catalog("hipparcos", 180.0, 45.0)
        assert "hip_id" in result.columns
        assert abs(result.iloc[0]["ra"] - 180.0) < 0.01
        assert result.iloc[0]["catalog"] == "hipparcos"
        assert "RArad" not in result.columns
        assert "DErad" not in result.columns

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_hipparcos_without_rarad(
        self, mock_vizier_cls, vizier: VizierSource
    ) -> None:
        """#249: VizieR may omit RArad/DErad; ra/dec must be derived from RAhms/DEdms."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "HIP": [2958],
                "RAhms": ["00 37 33.98"],
                "DEdms": ["+41 25 07.0"],
                "Vmag": [8.65],
                "Plx": [0.34],
                "e_Plx": [1.20],
                "pmRA": [4.62],
                "pmDE": [-36.75],
                "B-V": [1.332],
                "SpType": ["K2"],
            }
        )
        result = await vizier.query_catalog("hipparcos", 10.0, 41.0, 1.0, 100)
        assert "ra" in result.columns
        assert "dec" in result.columns
        assert abs(result.iloc[0]["ra"] - 9.3916) < 0.01
        assert abs(result.iloc[0]["dec"] - 41.4186) < 0.01


class TestQueryRosat:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_rosat_impl(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "1RXS": ["1RXS J120000.0+450000"],
                "RAJ2000": [180.0],
                "DEJ2000": [45.0],
                "Count": [0.15],
                "e_Count": [0.03],
                "HR1": [0.5],
                "HR2": [-0.1],
                "Extent": [0],
            }
        )
        result = await vizier.query_catalog("rosat", 180.0, 45.0)
        assert "rosat_id" in result.columns
        assert "xray_count" in result.columns
        assert result.iloc[0]["catalog"] == "rosat"


# -- Stale cache fallback on error -------------------------------------------


class TestStaleCacheFallback:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_vizier_error_returns_stale(self, mock_vizier_cls, vizier: VizierSource) -> None:
        # Pre-populate cache with config-versioned key
        gaia_hash = _CATALOG_CONFIG_HASHES["gaia"]
        cache_key = f"gaia:180.0:45.0:0.1:1000:{gaia_hash}"
        await vizier._cache.set(
            "vizier",
            cache_key,
            [{"ra": 180.0, "dec": 45.0, "source_id": "stale"}],
            ttl=1,
        )
        # Expire it logically
        import json

        raw_key = f"aetharis:vizier:{cache_key}"
        raw = await vizier._cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await vizier._cache._redis.set(raw_key, json.dumps(payload))

        mock_vizier_cls.return_value.query_region.side_effect = Exception("timeout")
        result = await vizier.query_catalog("gaia", 180.0, 45.0, 0.1, 1000)
        assert len(result) == 1
        assert result.iloc[0]["source_id"] == "stale"


# -- query_catalog / query_multiple -------------------------------------------


class TestQueryCatalog:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_unknown_catalog_returns_empty(
        self, mock_vizier_cls, vizier: VizierSource
    ) -> None:
        result = await vizier.query_catalog("nonexistent", 180.0, 45.0)
        assert result.empty

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_routes_to_correct_function(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "Source": [1],
                "RA_ICRS": [180.0],
                "DE_ICRS": [45.0],
                "Plx": [1.0],
                "e_Plx": [0.1],
                "pmRA": [0.0],
                "pmDE": [0.0],
                "Gmag": [14.0],
                "BPmag": [14.5],
                "RPmag": [13.5],
                "BP-RP": [1.0],
                "RV": [0.0],
                "Teff": [5500],
                "logg": [4.4],
            }
        )
        result = await vizier.query_catalog("gaia", 180.0, 45.0)
        assert not result.empty

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_case_insensitive(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "Source": [1],
                "RA_ICRS": [180.0],
                "DE_ICRS": [45.0],
                "Plx": [1.0],
                "e_Plx": [0.1],
                "pmRA": [0.0],
                "pmDE": [0.0],
                "Gmag": [14.0],
                "BPmag": [14.5],
                "RPmag": [13.5],
                "BP-RP": [1.0],
                "RV": [0.0],
                "Teff": [5500],
                "logg": [4.4],
            }
        )
        result = await vizier.query_catalog("GAIA", 180.0, 45.0)
        assert not result.empty


# -- Crossmatch ---------------------------------------------------------------


class TestCrossmatchEdgeCases:
    def test_empty_df1_returns_df1(self):
        df1 = pd.DataFrame(columns=["ra", "dec"])
        df2 = pd.DataFrame({"ra": [10.0], "dec": [20.0]})
        result = crossmatch_catalogs(df1, df2)
        assert result.empty

    def test_empty_df2_returns_df1(self):
        df1 = pd.DataFrame({"ra": [10.0], "dec": [20.0], "mag": [15.0]})
        df2 = pd.DataFrame(columns=["ra", "dec"])
        result = crossmatch_catalogs(df1, df2)
        assert len(result) == 1

    def test_all_nan_coords_df1(self):
        df1 = pd.DataFrame({"ra": [np.nan], "dec": [np.nan]})
        df2 = pd.DataFrame({"ra": [10.0], "dec": [20.0]})
        result = crossmatch_catalogs(df1, df2)
        pd.testing.assert_frame_equal(result, df1)

    def test_all_nan_coords_df2(self):
        df1 = pd.DataFrame({"ra": [10.0], "dec": [20.0]})
        df2 = pd.DataFrame({"ra": [np.nan], "dec": [np.nan]})
        result = crossmatch_catalogs(df1, df2)
        pd.testing.assert_frame_equal(result, df1)


class TestCrossmatchMatching:
    @pytest.fixture
    def close_pair(self):
        df1 = pd.DataFrame({"ra": [10.0, 20.0], "dec": [45.0, 45.0], "source_id": ["a", "b"]})
        df2 = pd.DataFrame(
            {
                "ra": [10.00005, 20.00005],
                "dec": [45.00005, 45.00005],
                "j_mag": [14.0, 15.0],
            }
        )
        return df1, df2

    @pytest.fixture
    def far_pair(self):
        df1 = pd.DataFrame({"ra": [10.0], "dec": [45.0], "source_id": ["a"]})
        df2 = pd.DataFrame({"ra": [10.1], "dec": [45.1], "j_mag": [14.0]})
        return df1, df2

    def test_close_match(self, close_pair):
        df1, df2 = close_pair
        result = crossmatch_catalogs(df1, df2, max_sep_arcsec=2.0)
        assert "j_mag" in result.columns
        assert "xmatch_dist_arcsec" in result.columns
        assert result["xmatch_dist_arcsec"].notna().all()

    def test_no_match_beyond_threshold(self, far_pair):
        df1, df2 = far_pair
        result = crossmatch_catalogs(df1, df2, max_sep_arcsec=2.0)
        assert result["xmatch_dist_arcsec"].isna().all()

    def test_column_suffix(self, close_pair):
        df1, df2 = close_pair
        result = crossmatch_catalogs(df1, df2, suffix="_cat2")
        assert "ra_cat2" in result.columns
        assert "dec_cat2" in result.columns

    def test_xmatch_idx_dropped(self, close_pair):
        df1, df2 = close_pair
        result = crossmatch_catalogs(df1, df2)
        assert "xmatch_idx" not in result.columns

    def test_string_columns_preserved(self, close_pair):
        df1, _ = close_pair
        df2 = pd.DataFrame(
            {
                "ra": [10.00005, 20.00005],
                "dec": [45.00005, 45.00005],
                "j_mag": [14.0, 15.0],
                "tmass_id": ["05350404-0528206", "05350391-0528087"],
            }
        )
        result = crossmatch_catalogs(df1, df2, max_sep_arcsec=2.0)
        assert "tmass_id" in result.columns
        assert result["tmass_id"].notna().all()

    @patch(
        "backend.shared.data_sources.vizier.match_coordinates_sky",
        side_effect=ModuleNotFoundError("No module named 'scipy'"),
    )
    def test_scipy_missing_raises(self, mock_mcs):
        df1 = pd.DataFrame({"ra": [10.0], "dec": [45.0]})
        df2 = pd.DataFrame({"ra": [10.0001], "dec": [45.0001]})
        from backend.core.exceptions import ServiceUnavailableError

        with pytest.raises(ServiceUnavailableError, match="scipy is required"):
            crossmatch_catalogs(df1, df2)


class TestCrossmatchCatalogPrefix:
    """#361: catalog_prefix avoids column collisions in chained crossmatch."""

    @pytest.fixture
    def base_df(self):
        return pd.DataFrame(
            {
                "ra": [10.0, 20.0],
                "dec": [45.0, 45.0],
                "source_id": ["a", "b"],
                "catalog": ["gaia", "gaia"],
            }
        )

    @pytest.fixture
    def cat_2mass(self):
        return pd.DataFrame(
            {
                "ra": [10.00005, 20.00005],
                "dec": [45.00005, 45.00005],
                "j_mag": [14.0, 15.0],
                "catalog": ["2mass", "2mass"],
            }
        )

    @pytest.fixture
    def cat_sdss(self):
        return pd.DataFrame(
            {
                "ra": [10.00003, 20.00003],
                "dec": [45.00003, 45.00003],
                "sdss_g": [17.0, 18.0],
                "catalog": ["sdss", "sdss"],
            }
        )

    @pytest.fixture
    def cat_allwise(self):
        return pd.DataFrame(
            {
                "ra": [10.00004, 20.00004],
                "dec": [45.00004, 45.00004],
                "w1_mag": [12.0, 12.5],
                "catalog": ["allwise", "allwise"],
            }
        )

    def test_catalog_prefix_renames_collisions(self, base_df, cat_2mass):
        result = crossmatch_catalogs(
            base_df,
            cat_2mass,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
        )
        # Collision columns get _2mass suffix
        assert "ra_2mass" in result.columns
        assert "dec_2mass" in result.columns
        assert "catalog_2mass" in result.columns
        # Distance column includes catalog prefix
        assert "xmatch_dist_2mass_arcsec" in result.columns
        # Unique column keeps original name
        assert "j_mag" in result.columns
        # Original columns still present
        assert "ra" in result.columns
        assert "dec" in result.columns
        assert "catalog" in result.columns

    def test_catalog_prefix_dist_per_catalog(self, base_df, cat_2mass, cat_sdss):
        """Each catalog crossmatch produces a distinct distance column."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
        )
        result = crossmatch_catalogs(
            result,
            cat_sdss,
            max_sep_arcsec=2.0,
            catalog_prefix="sdss",
        )
        assert "xmatch_dist_2mass_arcsec" in result.columns
        assert "xmatch_dist_sdss_arcsec" in result.columns
        # Both distance values are non-NaN (close matches)
        assert result["xmatch_dist_2mass_arcsec"].notna().all()
        assert result["xmatch_dist_sdss_arcsec"].notna().all()

    def test_chained_3_catalogs_no_collision(
        self,
        base_df,
        cat_2mass,
        cat_sdss,
        cat_allwise,
    ):
        """Chaining 3 crossmatches produces distinct columns for each catalog."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
        )
        result = crossmatch_catalogs(
            result,
            cat_sdss,
            max_sep_arcsec=2.0,
            catalog_prefix="sdss",
        )
        result = crossmatch_catalogs(
            result,
            cat_allwise,
            max_sep_arcsec=2.0,
            catalog_prefix="allwise",
        )
        # Each catalog has its own distance column
        assert "xmatch_dist_2mass_arcsec" in result.columns
        assert "xmatch_dist_sdss_arcsec" in result.columns
        assert "xmatch_dist_allwise_arcsec" in result.columns
        # Each catalog has its own ra/dec/catalog columns
        assert "ra_2mass" in result.columns
        assert "ra_sdss" in result.columns
        assert "ra_allwise" in result.columns
        assert "dec_2mass" in result.columns
        assert "dec_sdss" in result.columns
        assert "dec_allwise" in result.columns
        assert "catalog_2mass" in result.columns
        assert "catalog_sdss" in result.columns
        assert "catalog_allwise" in result.columns
        # Unique columns keep their original names
        assert "j_mag" in result.columns
        assert "sdss_g" in result.columns
        assert "w1_mag" in result.columns
        # No duplicated column names
        assert not result.columns.duplicated().any()

    def test_backward_compat_no_prefix(self, base_df, cat_2mass):
        """Without catalog_prefix, legacy suffix behaviour is preserved."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass,
            max_sep_arcsec=2.0,
        )
        # Legacy _2 suffix for collisions
        assert "ra_2" in result.columns
        assert "dec_2" in result.columns
        # Legacy distance column name
        assert "xmatch_dist_arcsec" in result.columns
        # catalog_prefix was not passed, so no _2mass columns
        assert "ra_2mass" not in result.columns

    def test_backward_compat_custom_suffix(self, base_df, cat_2mass):
        """Custom suffix still works when catalog_prefix is None."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass,
            max_sep_arcsec=2.0,
            suffix="_cat2",
        )
        assert "ra_cat2" in result.columns
        assert "dec_cat2" in result.columns
        assert "xmatch_dist_arcsec" in result.columns


class TestCrossmatchCanonicalDistColumn:
    """GH-424: crossmatch with catalog_prefix must also produce xmatch_dist_arcsec."""

    @pytest.fixture
    def base_df(self):
        return pd.DataFrame(
            {
                "ra": [10.0, 20.0],
                "dec": [45.0, 45.0],
                "source_id": ["a", "b"],
            }
        )

    @pytest.fixture
    def cat_close(self):
        return pd.DataFrame(
            {
                "ra": [10.00005, 20.00005],
                "dec": [45.00005, 45.00005],
                "j_mag": [14.0, 15.0],
            }
        )

    @pytest.fixture
    def cat_farther(self):
        return pd.DataFrame(
            {
                "ra": [10.0001, 20.0001],
                "dec": [45.0001, 45.0001],
                "sdss_g": [17.0, 18.0],
            }
        )

    def test_single_prefix_produces_canonical_column(self, base_df, cat_close):
        """Single crossmatch with prefix must produce both prefixed and canonical columns."""
        result = crossmatch_catalogs(
            base_df,
            cat_close,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
        )
        assert "xmatch_dist_2mass_arcsec" in result.columns
        assert "xmatch_dist_arcsec" in result.columns
        # Both columns must have the same values
        pd.testing.assert_series_equal(
            result["xmatch_dist_arcsec"],
            result["xmatch_dist_2mass_arcsec"],
            check_names=False,
        )

    def test_chained_canonical_is_elementwise_min(self, base_df, cat_close, cat_farther):
        """Chained crossmatches: canonical column = element-wise min of all distances."""
        result = crossmatch_catalogs(
            base_df,
            cat_close,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
        )
        result = crossmatch_catalogs(
            result,
            cat_farther,
            max_sep_arcsec=2.0,
            catalog_prefix="sdss",
        )
        assert "xmatch_dist_arcsec" in result.columns
        assert "xmatch_dist_2mass_arcsec" in result.columns
        assert "xmatch_dist_sdss_arcsec" in result.columns
        # Canonical must be <= both prefixed distances (element-wise min)
        canon = result["xmatch_dist_arcsec"]
        dist_2mass = result["xmatch_dist_2mass_arcsec"]
        dist_sdss = result["xmatch_dist_sdss_arcsec"]
        assert (canon <= dist_2mass).all()
        assert (canon <= dist_sdss).all()

    def test_no_prefix_unchanged(self, base_df, cat_close):
        """Without prefix, only canonical column exists (no duplication)."""
        result = crossmatch_catalogs(
            base_df,
            cat_close,
            max_sep_arcsec=2.0,
        )
        assert "xmatch_dist_arcsec" in result.columns
        # No prefixed column
        prefixed = [
            c for c in result.columns if c.startswith("xmatch_dist_") and c != "xmatch_dist_arcsec"
        ]
        assert len(prefixed) == 0


class TestCrossmatchKeepColumns:
    """GH-487: keep_columns filters secondary catalog columns."""

    @pytest.fixture
    def base_df(self):
        return pd.DataFrame(
            {
                "ra": [10.0, 20.0],
                "dec": [45.0, 45.0],
                "source_id": ["a", "b"],
                "catalog": ["gaia", "gaia"],
                "phot_g_mean_mag": [14.0, 15.0],
            }
        )

    @pytest.fixture
    def cat_2mass_full(self):
        """2MASS catalog with all columns (post-rename)."""
        return pd.DataFrame(
            {
                "ra": [10.00005, 20.00005],
                "dec": [45.00005, 45.00005],
                "tmass_id": ["J12000000+4500000", "J12000001+4500001"],
                "j_mag": [13.5, 14.0],
                "j_mag_err": [0.03, 0.04],
                "h_mag": [12.8, 13.2],
                "h_mag_err": [0.03, 0.04],
                "k_mag": [12.5, 12.9],
                "k_mag_err": [0.03, 0.04],
                "catalog": ["2mass", "2mass"],
            }
        )

    def test_keep_columns_filters_unwanted(self, base_df, cat_2mass_full):
        """Only columns in keep_columns are added from df2."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass_full,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
            keep_columns=["tmass_id", "j_mag", "j_mag_err"],
        )
        # Kept columns present
        assert "tmass_id" in result.columns
        assert "j_mag" in result.columns
        assert "j_mag_err" in result.columns
        # Filtered-out columns absent
        assert "h_mag" not in result.columns
        assert "k_mag" not in result.columns
        # Collision columns (ra, dec, catalog) not in keep_columns => skipped
        assert "ra_2mass" not in result.columns
        assert "dec_2mass" not in result.columns
        assert "catalog_2mass" not in result.columns

    def test_keep_columns_none_keeps_all(self, base_df, cat_2mass_full):
        """keep_columns=None preserves backward compat (all columns kept)."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass_full,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
            keep_columns=None,
        )
        # All secondary columns present (with collision suffixes)
        assert "tmass_id" in result.columns
        assert "j_mag" in result.columns
        assert "h_mag" in result.columns
        assert "k_mag" in result.columns
        assert "ra_2mass" in result.columns
        assert "dec_2mass" in result.columns
        assert "catalog_2mass" in result.columns

    def test_distance_columns_unaffected(self, base_df, cat_2mass_full):
        """Distance columns are added before the filter loop, so always present."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass_full,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
            keep_columns=["tmass_id"],
        )
        assert "xmatch_dist_2mass_arcsec" in result.columns
        assert "xmatch_dist_arcsec" in result.columns

    def test_gaia_base_columns_unaffected(self, base_df, cat_2mass_full):
        """Gaia base columns (df1) are never filtered."""
        result = crossmatch_catalogs(
            base_df,
            cat_2mass_full,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
            keep_columns=["tmass_id"],
        )
        assert "source_id" in result.columns
        assert "phot_g_mean_mag" in result.columns
        assert "ra" in result.columns
        assert "dec" in result.columns
        assert "catalog" in result.columns

    def test_chained_keep_columns(self, base_df, cat_2mass_full):
        """Chained crossmatch with keep_columns on each works correctly."""
        cat_sdss = pd.DataFrame(
            {
                "ra": [10.00003, 20.00003],
                "dec": [45.00003, 45.00003],
                "sdss_id": [111, 222],
                "sdss_g": [17.0, 18.0],
                "sdss_g_err": [0.03, 0.04],
                "sdss_r": [16.5, 17.5],
                "sdss_r_err": [0.02, 0.03],
                "catalog": ["sdss", "sdss"],
            }
        )
        result = crossmatch_catalogs(
            base_df,
            cat_2mass_full,
            max_sep_arcsec=2.0,
            catalog_prefix="2mass",
            keep_columns=["tmass_id", "j_mag"],
        )
        result = crossmatch_catalogs(
            result,
            cat_sdss,
            max_sep_arcsec=2.0,
            catalog_prefix="sdss",
            keep_columns=["sdss_id", "sdss_g"],
        )
        # 2MASS: only kept columns
        assert "tmass_id" in result.columns
        assert "j_mag" in result.columns
        assert "h_mag" not in result.columns
        # SDSS: only kept columns
        assert "sdss_id" in result.columns
        assert "sdss_g" in result.columns
        assert "sdss_r" not in result.columns
        # Distance columns for both
        assert "xmatch_dist_2mass_arcsec" in result.columns
        assert "xmatch_dist_sdss_arcsec" in result.columns
        assert "xmatch_dist_arcsec" in result.columns

    def test_catalog_configs_crossmatch_columns_valid(self):
        """All crossmatch_columns reference real post-rename column names."""
        for cat_name, config in CATALOG_CONFIGS.items():
            xm_cols = config.get("crossmatch_columns")
            if xm_cols is None:
                # Gaia has no crossmatch_columns (always base)
                assert cat_name == "gaia"
                continue
            rename_values = set(config["rename"].values())
            for col in xm_cols:
                assert col in rename_values, (
                    f"{cat_name}: crossmatch_columns entry '{col}' not found in rename values"
                )


# -- SIMBAD name resolution ---------------------------------------------------


class TestResolveObjectName:
    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_resolve_known_object(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_result = MagicMock()
        mock_result.__len__ = lambda _self: 1
        mock_result.columns = ["ra", "dec"]
        mock_result.__getitem__ = lambda _self, key: {"ra": [83.82208], "dec": [-5.39111]}[key]
        mock_simbad_cls.query_object.return_value = mock_result
        result = await vizier.resolve_object_name("M42")
        assert result is not None
        assert "ra" in result
        assert result["name"] == "M42"

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_resolve_unknown_object(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_simbad_cls.query_object.return_value = None
        result = await vizier.resolve_object_name("FAKE_XYZ")
        assert result is None

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_connection_error_raises(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_simbad_cls.query_object.side_effect = ConnectionError("refused")
        with pytest.raises(SimbadError):
            await vizier.resolve_object_name("M42")

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_timeout_raises(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_simbad_cls.query_object.side_effect = TimeoutError("timed out")
        with pytest.raises(SimbadError):
            await vizier.resolve_object_name("M42")

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_generic_error_returns_none(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_simbad_cls.query_object.side_effect = ValueError("some error")
        result = await vizier.resolve_object_name("M42")
        assert result is None

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_missing_ra_dec_returns_none(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_result = MagicMock()
        mock_result.__len__ = lambda _self: 1
        mock_result.columns = ["main_id", "otype"]
        mock_simbad_cls.query_object.return_value = mock_result
        result = await vizier.resolve_object_name("M42")
        assert result is None

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_network_keyword_in_generic_error(
        self, mock_simbad_cls, vizier: VizierSource
    ) -> None:
        mock_simbad_cls.query_object.side_effect = RuntimeError("connection reset by peer")
        with pytest.raises(SimbadError):
            await vizier.resolve_object_name("M42")


# -- SIMBAD cache (GH-476) ----------------------------------------------------


class TestResolveObjectNameCache:
    """GH-476: resolve_object_name must cache via Redis."""

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_cache_hit_skips_simbad(self, mock_simbad_cls, vizier: VizierSource) -> None:
        cached = {"ra": 83.82208, "dec": -5.39111, "name": "M42"}
        await vizier._cache.set("simbad", "resolve:m42", cached, ttl=3600)

        result = await vizier.resolve_object_name("M42")
        assert result == cached
        mock_simbad_cls.query_object.assert_not_called()

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_miss_calls_simbad_and_caches(
        self, mock_simbad_cls, vizier: VizierSource
    ) -> None:
        mock_result = MagicMock()
        mock_result.__len__ = lambda _self: 1
        mock_result.columns = ["ra", "dec"]
        mock_result.__getitem__ = lambda _self, key: {"ra": [83.82208], "dec": [-5.39111]}[key]
        mock_simbad_cls.query_object.return_value = mock_result

        result = await vizier.resolve_object_name("M42")
        assert result is not None
        assert result["ra"] == 83.82208

        mock_simbad_cls.query_object.reset_mock()
        result2 = await vizier.resolve_object_name("M42")
        assert result2 == result
        mock_simbad_cls.query_object.assert_not_called()

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_network_error_returns_stale(self, mock_simbad_cls, vizier: VizierSource) -> None:
        import json
        import time

        stale = {"ra": 83.82208, "dec": -5.39111, "name": "M42"}
        payload = {"_value": stale, "_expires_at": time.time() - 100}
        await vizier._cache._redis.set(
            "aetharis:simbad:resolve:m42",
            json.dumps(payload),
            ex=86400,
        )

        mock_simbad_cls.query_object.side_effect = ConnectionError("refused")
        result = await vizier.resolve_object_name("M42")
        assert result == stale

    @patch("backend.shared.data_sources.vizier.Simbad")
    async def test_negative_result_cached(self, mock_simbad_cls, vizier: VizierSource) -> None:
        mock_simbad_cls.query_object.return_value = None

        result = await vizier.resolve_object_name("FAKE_XYZ")
        assert result is None

        mock_simbad_cls.query_object.reset_mock()
        result2 = await vizier.resolve_object_name("FAKE_XYZ")
        assert result2 is None
        mock_simbad_cls.query_object.assert_not_called()


# -- Mock fallback -----------------------------------------------------------


class TestNonConnectionErrorFallback:
    async def test_regression_F182_no_cache_raises_unavailable(self, vizier: VizierSource) -> None:
        """F-182: VizieR down + no stale cache must raise, not return mock data."""
        from backend.core.exceptions import ServiceUnavailableError

        with patch.object(vizier, "_query_vizier") as mock_q:
            mock_q.side_effect = RuntimeError("parse error")
            with pytest.raises(ServiceUnavailableError, match="VizieR temporarily unavailable"):
                await vizier.query_catalog("gaia", 180.0, 45.0)


class TestMockFallback:
    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_mock_mode_returns_data(self, mock_vizier_cls, cache: RedisCache) -> None:
        vizier = VizierSource(cache=cache, use_mock_data=True)
        result = await vizier.query_catalog("gaia", 180.0, 45.0)
        assert isinstance(result, pd.DataFrame)
        # VizieR should NOT have been called
        mock_vizier_cls.return_value.query_region.assert_not_called()

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_mock_mode_gaia_has_full_schema(self, mock_vizier_cls, cache: RedisCache) -> None:
        vizier = VizierSource(cache=cache, use_mock_data=True)
        result = await vizier.query_catalog("gaia", 180.0, 45.0)
        expected = set(CATALOG_INFO["gaia"].columns.keys()) | {"catalog"}
        assert set(result.columns) == expected

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_mock_mode_2mass_has_full_schema(
        self, mock_vizier_cls, cache: RedisCache
    ) -> None:
        vizier = VizierSource(cache=cache, use_mock_data=True)
        result = await vizier.query_catalog("2mass", 180.0, 45.0)
        expected = set(CATALOG_INFO["2mass"].columns.keys()) | {"catalog"}
        assert set(result.columns) == expected

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_mock_mode_sdss_has_full_schema(self, mock_vizier_cls, cache: RedisCache) -> None:
        vizier = VizierSource(cache=cache, use_mock_data=True)
        result = await vizier.query_catalog("sdss", 180.0, 45.0)
        expected = set(CATALOG_INFO["sdss"].columns.keys()) | {"catalog"}
        assert set(result.columns) == expected


class TestMockDataSchema:
    """GH-489: _generate_mock_data produces full catalog schemas."""

    @pytest.mark.parametrize("catalog_key", list(CATALOG_INFO.keys()))
    def test_all_catalogs_produce_correct_columns(self, catalog_key: str) -> None:
        df = _generate_mock_data(catalog_key, 180.0, 45.0, 10)
        expected = set(CATALOG_INFO[catalog_key].columns.keys()) | {"catalog"}
        assert set(df.columns) == expected, (
            f"{catalog_key}: expected {expected}, got {set(df.columns)}"
        )

    @pytest.mark.parametrize("catalog_key", list(CATALOG_INFO.keys()))
    def test_all_catalogs_row_count(self, catalog_key: str) -> None:
        df = _generate_mock_data(catalog_key, 180.0, 45.0, 10)
        assert len(df) == 10

    @pytest.mark.parametrize("catalog_key", list(CATALOG_INFO.keys()))
    def test_all_catalogs_catalog_column(self, catalog_key: str) -> None:
        df = _generate_mock_data(catalog_key, 180.0, 45.0, 5)
        assert (df["catalog"] == catalog_key).all()

    @pytest.mark.parametrize("catalog_key", list(CATALOG_INFO.keys()))
    def test_str_columns_are_strings(self, catalog_key: str) -> None:
        info = CATALOG_INFO[catalog_key]
        df = _generate_mock_data(catalog_key, 180.0, 45.0, 5)
        for col_name, meta in info.columns.items():
            if meta.dtype == "str":
                assert pd.api.types.is_string_dtype(df[col_name]), (
                    f"{catalog_key}.{col_name} should be str"
                )

    @pytest.mark.parametrize("catalog_key", list(CATALOG_INFO.keys()))
    def test_float_columns_are_numeric(self, catalog_key: str) -> None:
        info = CATALOG_INFO[catalog_key]
        df = _generate_mock_data(catalog_key, 180.0, 45.0, 5)
        for col_name, meta in info.columns.items():
            if meta.dtype == "float":
                assert pd.api.types.is_float_dtype(df[col_name]), (
                    f"{catalog_key}.{col_name} should be float"
                )

    def test_ra_dec_near_input_coords(self) -> None:
        df = _generate_mock_data("gaia", 180.0, 45.0, 10)
        assert abs(df["ra"].mean() - 180.0) < 0.1
        assert abs(df["dec"].mean() - 45.0) < 0.1

    def test_unknown_catalog_fallback(self) -> None:
        df = _generate_mock_data("nonexistent", 180.0, 45.0, 10)
        assert set(df.columns) == {"ra", "dec", "catalog"}
        assert (df["catalog"] == "nonexistent").all()

    def test_limit_respected(self) -> None:
        df = _generate_mock_data("gaia", 180.0, 45.0, 3)
        assert len(df) == 3

    def test_limit_capped_at_10(self) -> None:
        df = _generate_mock_data("gaia", 180.0, 45.0, 100)
        assert len(df) == 10


class TestRegressionF286SharedHelper:
    """F-286: catalog queries use shared _query_single_catalog helper."""

    def test_catalog_configs_covers_all_catalogs(self):
        for key in CATALOGS:
            assert key in CATALOG_CONFIGS, f"Missing config for {key}"

    def test_catalog_configs_have_required_keys(self):
        for key, config in CATALOG_CONFIGS.items():
            assert "columns" in config, f"{key} missing columns"
            assert "rename" in config, f"{key} missing rename"

    @patch("backend.shared.data_sources.vizier.Vizier")
    async def test_query_single_catalog_sdss(self, mock_vizier_cls, vizier: VizierSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_result(
            {
                "RA_ICRS": [180.0],
                "DE_ICRS": [45.0],
                "umag": [18.0],
                "gmag": [17.0],
                "rmag": [16.5],
                "imag": [16.0],
                "zmag": [15.8],
                "e_umag": [0.05],
                "e_gmag": [0.03],
                "e_rmag": [0.02],
                "e_imag": [0.02],
                "e_zmag": [0.03],
                "objID": [123456],
            }
        )
        result = await vizier._query_single_catalog("sdss", 180.0, 45.0)
        assert "sdss_u" in result.columns
        assert result.iloc[0]["catalog"] == "sdss"

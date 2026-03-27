"""Tests for CatalogService -- catalog queries, crossmatch, LLM, history."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import ConflictError, NotFoundError
from backend.modules.cosmic_queries.models import QueryHistory
from backend.modules.cosmic_queries.service import CatalogService


@pytest.fixture
def mock_vizier():
    """Mock VizierSource with common methods."""
    vizier = AsyncMock()
    vizier.query_catalog = AsyncMock(return_value=pd.DataFrame())
    vizier.query_multiple_catalogs = AsyncMock(return_value={})
    vizier.resolve_object_name = AsyncMock(return_value=None)
    return vizier


@pytest.fixture
def mock_cache():
    """Mock RedisCache."""
    return AsyncMock()


@pytest.fixture
def mock_llm():
    """Mock LLMClient."""
    llm = MagicMock()
    llm.is_available = True
    llm.get_status = AsyncMock(
        return_value={
            "available": True,
            "provider": "local",
            "model": "qwen2.5",
        }
    )
    return llm


@pytest.fixture
def service(mock_vizier, mock_cache, mock_llm, mock_anomaly_factory):
    """CatalogService with all mocked dependencies."""
    return CatalogService(
        vizier=mock_vizier,
        cache=mock_cache,
        db=AsyncMock(),
        llm=mock_llm,
        anomaly_factory=mock_anomaly_factory,
    )


@pytest.fixture
def service_no_llm(mock_vizier, mock_cache, mock_anomaly_factory):
    """CatalogService without LLM."""
    return CatalogService(
        vizier=mock_vizier,
        cache=mock_cache,
        db=AsyncMock(),
        anomaly_factory=mock_anomaly_factory,
    )


def _make_gaia_df(n: int = 5, ra: float = 10.0, dec: float = 41.0) -> pd.DataFrame:
    """Generate a mock Gaia catalog result."""
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "source_id": [f"Gaia DR3 {i}" for i in range(n)],
            "ra": ra + rng.normal(0, 0.01, n),
            "dec": dec + rng.normal(0, 0.01, n),
            "phot_g_mean_mag": 10.0 + rng.normal(0, 2, n),
            "bp_rp": 0.5 + rng.normal(0, 0.3, n),
            "catalog": "gaia",
        }
    )


def _make_2mass_df(n: int = 3, ra: float = 10.0, dec: float = 41.0) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "tmass_id": [f"2M{i}" for i in range(n)],
            "ra": ra + rng.normal(0, 0.01, n),
            "dec": dec + rng.normal(0, 0.01, n),
            "j_mag": 8.0 + rng.normal(0, 1, n),
            "k_mag": 7.5 + rng.normal(0, 1, n),
            "catalog": "2mass",
        }
    )


def _make_hipparcos_df(n: int = 2, ra: float = 10.0, dec: float = 41.0) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "hip_id": [f"HIP{i}" for i in range(n)],
            "ra": ra + rng.normal(0, 0.01, n),
            "dec": dec + rng.normal(0, 0.01, n),
            "hip_vmag": 6.0 + rng.normal(0, 1, n),
            "catalog": "hipparcos",
        }
    )


# -- Sanitization -----------------------------------------------------------


class TestSanitization:
    def test_sanitize_object_name(self, service: CatalogService) -> None:
        assert service._sanitize_object_name("M 31") == "M 31"

    def test_sanitize_control_chars(self, service: CatalogService) -> None:
        assert service._sanitize_object_name("M\x0031") == "M31"

    def test_sanitize_too_long(self, service: CatalogService) -> None:
        long_name = "x" * 300
        assert len(service._sanitize_object_name(long_name)) == 200

    def test_sanitize_whitespace(self, service: CatalogService) -> None:
        assert service._sanitize_object_name("  M  31  ") == "M 31"


# -- SED via service --------------------------------------------------------


class TestBuildSED:
    def test_build_sed_delegates_to_calculator(self, service: CatalogService) -> None:
        magnitudes = [{"band": "phot_g_mean_mag", "value": 10.0}]
        result = service.build_sed(magnitudes)
        assert "wavelengths_um" in result
        assert "fluxes_jy" in result
        assert len(result["wavelengths_um"]) == 1

    def test_build_sed_with_teff(self, service: CatalogService) -> None:
        magnitudes = [
            {"band": "phot_g_mean_mag", "value": 10.0},
            {"band": "j_mag", "value": 9.0},
        ]
        result = service.build_sed(magnitudes, teff=5800.0)
        assert "blackbody_wavelengths_um" in result


# -- Catalog listing --------------------------------------------------------


class TestListCatalogs:
    async def test_returns_dict(self, service: CatalogService) -> None:
        catalogs = await service.list_catalogs()
        assert isinstance(catalogs, dict)
        assert "gaia" in catalogs
        assert len(catalogs) == 9

    async def test_catalog_has_name_field(self, service: CatalogService) -> None:
        catalogs = await service.list_catalogs()
        for cat_info in catalogs.values():
            assert hasattr(cat_info, "name")


# -- Object resolution ------------------------------------------------------


class TestResolveObject:
    async def test_resolve_known_object(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.resolve_object_name.return_value = {
            "name": "M31",
            "ra": 10.6847,
            "dec": 41.2687,
        }
        result = await service.resolve_object("M31")
        assert result is not None
        assert result["name"] == "M31"

    async def test_resolve_unknown_returns_none(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.resolve_object_name.return_value = None
        result = await service.resolve_object("nonexistent_xyz")
        assert result is None

    async def test_resolve_sanitizes_name(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.resolve_object_name.return_value = None
        await service.resolve_object("M\x0031")
        mock_vizier.resolve_object_name.assert_called_once_with("M31")


# -- Individual catalog queries ---------------------------------------------


class TestQueryCatalog:
    async def test_query_gaia(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = _make_gaia_df()
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 5
        assert result["total_fetched"] == 5
        assert result["is_truncated"] is False
        assert result["has_more"] is False
        assert result["catalog"] == "gaia"

    async def test_query_2mass(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = _make_2mass_df()
        result = await service.query_catalog("2mass", ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 3
        assert result["is_truncated"] is False
        assert result["has_more"] is False

    async def test_query_sdss(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "sdss_g": [15.0], "catalog": ["sdss"]}
        )
        result = await service.query_catalog("sdss", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_allwise(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "w1_mag": [12.0], "catalog": ["allwise"]}
        )
        result = await service.query_catalog("allwise", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_panstarrs(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "ps_g": [14.0], "catalog": ["panstarrs"]}
        )
        result = await service.query_catalog("panstarrs", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_galex(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "fuv_mag": [18.0], "catalog": ["galex"]}
        )
        result = await service.query_catalog("galex", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_apass(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "apass_v": [11.0], "catalog": ["apass"]}
        )
        result = await service.query_catalog("apass", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_hipparcos(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "hip_vmag": [5.0], "catalog": ["hipparcos"]}
        )
        result = await service.query_catalog("hipparcos", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_rosat(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "xray_count": [0.5], "catalog": ["rosat"]}
        )
        result = await service.query_catalog("rosat", ra=10.0, dec=41.0)
        assert result["success"] is True

    async def test_query_empty_result(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame()
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 0
        assert result["total_fetched"] == 0
        assert result["is_truncated"] is False
        assert result["has_more"] is False

    async def test_query_invalid_catalog(self, service: CatalogService) -> None:
        with pytest.raises(NotFoundError, match="Unknown catalog"):
            await service.query_catalog("invalid_cat", ra=10.0, dec=41.0)

    async def test_query_with_offset(self, service: CatalogService, mock_vizier) -> None:
        df = _make_gaia_df(n=10)
        mock_vizier.query_catalog.return_value = df
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0, offset=5)
        assert result["count"] == 5  # records in data[] after offset
        assert result["total_fetched"] == 10  # total fetched from VizieR
        assert result["is_truncated"] is False
        assert result["has_more"] is False
        assert len(result["data"]) == 5

    async def test_nan_replaced_in_response(self, service: CatalogService, mock_vizier) -> None:
        df = pd.DataFrame({"ra": [10.0], "dec": [float("nan")], "catalog": ["gaia"]})
        mock_vizier.query_catalog.return_value = df
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["data"][0]["dec"] is None

    async def test_is_truncated_when_at_max_fetch_limit(
        self, service: CatalogService, mock_vizier
    ) -> None:
        """#376: is_truncated=True when VizieR returns exactly MAX_FETCH_LIMIT rows."""
        from backend.modules.cosmic_queries.service import MAX_FETCH_LIMIT

        df = _make_gaia_df(n=MAX_FETCH_LIMIT)
        mock_vizier.query_catalog.return_value = df
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["is_truncated"] is True
        assert result["total_fetched"] == MAX_FETCH_LIMIT
        assert result["has_more"] is True

    async def test_not_truncated_below_max_fetch_limit(
        self, service: CatalogService, mock_vizier
    ) -> None:
        """#376: is_truncated=False when VizieR returns fewer than MAX_FETCH_LIMIT rows."""
        mock_vizier.query_catalog.return_value = _make_gaia_df(n=100)
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["is_truncated"] is False
        assert result["total_fetched"] == 100


# -- Multi-catalog -----------------------------------------------------------


class TestQueryMulti:
    async def test_multi_returns_merged(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_multiple_catalogs.return_value = {
            "gaia": _make_gaia_df(3),
            "2mass": _make_2mass_df(2),
        }
        result = await service.query_multi(catalogs=["gaia", "2mass"], ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 5
        assert result["total_fetched"] == 5
        assert result["is_truncated"] is False
        assert result["has_more"] is False

    async def test_multi_with_offset_returns_correct_total(
        self, service: CatalogService, mock_vizier
    ) -> None:
        """#373: total_fetched must reflect real total, not capped by offset+limit."""
        mock_vizier.query_multiple_catalogs.return_value = {
            "gaia": _make_gaia_df(8),
            "2mass": _make_2mass_df(4),
        }
        result = await service.query_multi(
            catalogs=["gaia", "2mass"], ra=10.0, dec=41.0, limit=5, offset=3
        )
        assert result["count"] == 5  # records in data[]
        assert result["total_fetched"] == 12  # true total across both catalogs
        assert result["is_truncated"] is False
        assert result["has_more"] is True
        assert len(result["data"]) == 5

    async def test_multi_fetches_with_max_limit(self, service: CatalogService, mock_vizier) -> None:
        """#373: VizieR must receive MAX_FETCH_LIMIT, not offset+limit."""
        from backend.modules.cosmic_queries.service import MAX_FETCH_LIMIT

        mock_vizier.query_multiple_catalogs.return_value = {
            "gaia": _make_gaia_df(3),
        }
        await service.query_multi(catalogs=["gaia"], ra=10.0, dec=41.0, limit=10, offset=5)
        call_args = mock_vizier.query_multiple_catalogs.call_args
        assert call_args[0][4] == MAX_FETCH_LIMIT

    async def test_multi_empty(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_multiple_catalogs.return_value = {}
        result = await service.query_multi(catalogs=["gaia"], ra=10.0, dec=41.0)
        assert result["count"] == 0
        assert result["total_fetched"] == 0
        assert result["is_truncated"] is False
        assert result["has_more"] is False

    async def test_multi_no_parasitic_columns(self, service: CatalogService, mock_vizier) -> None:
        """#488: each record must only contain columns from its own catalog."""
        mock_vizier.query_multiple_catalogs.return_value = {
            "gaia": _make_gaia_df(2),
            "2mass": _make_2mass_df(2),
        }
        result = await service.query_multi(catalogs=["gaia", "2mass"], ra=10.0, dec=41.0)

        gaia_keys = {"source_id", "ra", "dec", "phot_g_mean_mag", "bp_rp", "catalog"}
        tmass_keys = {"tmass_id", "ra", "dec", "j_mag", "k_mag", "catalog"}

        for row in result["data"]:
            keys = set(row.keys())
            if row.get("catalog") == "gaia":
                assert keys == gaia_keys
            elif row.get("catalog") == "2mass":
                assert keys == tmass_keys

    async def test_multi_no_nan_or_null_from_other_catalogs(
        self, service: CatalogService, mock_vizier
    ) -> None:
        """#488: records must not contain NaN/None values leaked from concat."""
        mock_vizier.query_multiple_catalogs.return_value = {
            "gaia": _make_gaia_df(3),
            "2mass": _make_2mass_df(2),
        }
        result = await service.query_multi(catalogs=["gaia", "2mass"], ra=10.0, dec=41.0)

        for row in result["data"]:
            for key, val in row.items():
                if isinstance(val, float):
                    assert val == val, f"NaN found in key={key}"

    async def test_multi_nan_in_own_catalog_replaced(
        self, service: CatalogService, mock_vizier
    ) -> None:
        """#488: NaN values within a catalog's own data are replaced with None."""
        df = pd.DataFrame({"ra": [10.0], "dec": [float("nan")], "catalog": ["gaia"]})
        mock_vizier.query_multiple_catalogs.return_value = {"gaia": df}
        result = await service.query_multi(catalogs=["gaia"], ra=10.0, dec=41.0)
        assert result["data"][0]["dec"] is None


# -- Crossmatch --------------------------------------------------------------


class TestCrossmatch:
    async def test_crossmatch_calls_vizier(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = _make_gaia_df(3)
        result = await service.crossmatch(ra=10.0, dec=41.0, include_2mass=True)
        assert result["success"] is True

    async def test_crossmatch_empty_base(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.return_value = pd.DataFrame()
        result = await service.crossmatch(ra=10.0, dec=41.0)
        assert result["count"] == 0
        assert result["total_fetched"] == 0
        assert result["is_truncated"] is False
        assert result["has_more"] is False

    async def test_crossmatch_hipparcos(self, service: CatalogService, mock_vizier) -> None:
        """#249: Crossmatch with Hipparcos must not crash."""
        gaia = _make_gaia_df(3)
        hip = _make_hipparcos_df(2)
        mock_vizier.query_catalog.side_effect = lambda name, *_a, **_kw: (
            gaia if name == "gaia" else hip
        )
        result = await service.crossmatch(
            ra=10.0, dec=41.0, include_2mass=False, include_hipparcos=True
        )
        assert result["success"] is True
        assert result["count"] > 0


# -- LLM status/interpretation -----------------------------------------------


class TestLLMStatus:
    async def test_llm_available(self, service: CatalogService) -> None:
        status = await service.get_llm_status()
        assert status["available"] is True
        assert status["provider"] == "local"

    async def test_llm_not_configured(self, service_no_llm: CatalogService) -> None:
        status = await service_no_llm.get_llm_status()
        assert status["available"] is False


class TestInterpretAnomaly:
    async def test_interpret_calls_llm(self, service: CatalogService, mock_llm) -> None:
        anomaly = {"type": "photometric", "sigma": 5.0, "source_id": "123"}
        with patch(
            "backend.modules.cosmic_queries.catalog_intelligence_service.llm_interpret_anomaly",
            new_callable=AsyncMock,
            return_value="Possible variable star",
        ):
            result = await service.interpret_anomaly(anomaly)
            assert result["success"] is True
            assert result["interpretation"] == "Possible variable star"

    async def test_interpret_no_llm(self, service_no_llm: CatalogService) -> None:
        result = await service_no_llm.interpret_anomaly({"type": "test"})
        assert result["success"] is False

    async def test_interpret_empty_returns_failure(self, service: CatalogService, mock_llm) -> None:
        """#227: Empty LLM result must return success=False."""
        anomaly = {"type": "photometric", "sigma": 5.0}
        with patch(
            "backend.modules.cosmic_queries.catalog_intelligence_service.llm_interpret_anomaly",
            new_callable=AsyncMock,
            return_value="",
        ):
            result = await service.interpret_anomaly(anomaly)
            assert result["success"] is False
            assert "empty" in result["error"].lower()

    async def test_interpret_whitespace_returns_failure(
        self, service: CatalogService, mock_llm
    ) -> None:
        """#227: Whitespace-only LLM result must return success=False."""
        anomaly = {"type": "photometric", "sigma": 5.0}
        with patch(
            "backend.modules.cosmic_queries.catalog_intelligence_service.llm_interpret_anomaly",
            new_callable=AsyncMock,
            return_value="   \n  ",
        ):
            result = await service.interpret_anomaly(anomaly)
            assert result["success"] is False
            assert "empty" in result["error"].lower()


# -- Anomaly detection -------------------------------------------------------


class TestDetectAnomalies:
    async def test_detect_anomalies_returns_result(self, service: CatalogService) -> None:
        expected = {"success": True, "anomalies": [], "statistics": {}}
        service._anomaly_factory.mock_service.analyze_crossmatch_data.return_value = expected

        result = await service.detect_anomalies(
            [{"source_id": "s1", "phot_g_mean_mag": 12.0}],
        )
        assert result == expected

    async def test_detect_anomalies_passes_parameters(self, service: CatalogService) -> None:
        mock_analyze = service._anomaly_factory.mock_service.analyze_crossmatch_data
        mock_analyze.return_value = {"success": True}

        data = [{"source_id": "s1"}]
        await service.detect_anomalies(
            data,
            sigma_threshold=5.0,
            detect_photometric=False,
            detect_astrometric=True,
            detect_color=False,
            detect_missing=True,
        )

        mock_analyze.assert_called_once_with(
            data,
            sigma_threshold=5.0,
            detect_photometric=False,
            detect_astrometric=True,
            detect_color=False,
            detect_missing=True,
        )

    async def test_detect_anomalies_calls_factory(self, service: CatalogService) -> None:
        service._anomaly_factory.mock_service.analyze_crossmatch_data.return_value = {}

        await service.detect_anomalies([{"source_id": "s1"}])

        service._anomaly_factory.mock_service.analyze_crossmatch_data.assert_called_once()

    async def test_detect_anomalies_without_factory_raises(
        self,
        mock_vizier,
        mock_cache,
        mock_llm,
    ):
        from backend.core.exceptions import ServiceUnavailableError

        svc = CatalogService(
            vizier=mock_vizier,
            cache=mock_cache,
            db=AsyncMock(),
            llm=mock_llm,
        )
        with pytest.raises(ServiceUnavailableError, match="AnomalyService factory not configured"):
            await svc.detect_anomalies([{"source_id": "s1"}])


# -- Natural language interpretation -----------------------------------------


class TestInterpretQuery:
    async def test_interpret_object_query(self, service: CatalogService, mock_vizier) -> None:
        """LLM parses an object query and SIMBAD resolves coords."""
        mock_vizier.resolve_object_name.return_value = {
            "name": "M31",
            "ra": 10.6847,
            "dec": 41.2687,
        }
        with patch(
            "backend.modules.cosmic_queries.catalog_intelligence_service.parse_user_intent",
            new_callable=AsyncMock,
            return_value={
                "intent": "search_object",
                "object_name": "M31",
                "ra": None,
                "dec": None,
                "radius_deg": None,
                "catalogs": ["gaia"],
            },
        ):
            result = await service.interpret_query("bright stars near M31")
            assert result["success"] is True
            assert result["intent"] == "search_object"
            assert result["object_name"] == "M31"
            assert result["ra"] == pytest.approx(10.6847)
            assert result["dec"] == pytest.approx(41.2687)
            assert result["resolved_coords"] is not None

    async def test_interpret_coords_query(self, service: CatalogService) -> None:
        """LLM parses a coordinate-based query."""
        with patch(
            "backend.modules.cosmic_queries.catalog_intelligence_service.parse_user_intent",
            new_callable=AsyncMock,
            return_value={
                "intent": "search_region",
                "object_name": None,
                "ra": 83.63,
                "dec": -5.39,
                "radius_deg": 0.5,
                "catalogs": ["gaia", "2mass"],
            },
        ):
            result = await service.interpret_query("search RA=83.63 Dec=-5.39 radius 0.5")
            assert result["success"] is True
            assert result["intent"] == "search_region"
            assert result["ra"] == 83.63
            assert result["dec"] == -5.39
            assert result["radius_deg"] == 0.5
            assert result["resolved_coords"] is None

    async def test_interpret_llm_unavailable_fallback(self, service_no_llm: CatalogService) -> None:
        """Without LLM, falls back to regex parsing."""
        result = await service_no_llm.interpret_query("Show me NGC 224")
        assert result["success"] is True
        assert result["intent"] == "search_object"
        assert result["object_name"] == "NGC224"

    async def test_interpret_resolve_failure(self, service: CatalogService, mock_vizier) -> None:
        """SIMBAD returns None for unknown objects."""
        mock_vizier.resolve_object_name.return_value = None
        with patch(
            "backend.modules.cosmic_queries.catalog_intelligence_service.parse_user_intent",
            new_callable=AsyncMock,
            return_value={
                "intent": "search_object",
                "object_name": "FAKE_OBJ_999",
                "ra": None,
                "dec": None,
                "radius_deg": None,
                "catalogs": ["gaia"],
            },
        ):
            result = await service.interpret_query("search FAKE_OBJ_999")
            assert result["success"] is True
            assert result["error"] is not None
            assert "Could not resolve" in result["error"]


# -- Timeouts / errors -------------------------------------------------------


class TestErrors:
    async def test_timeout_error(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.side_effect = TimeoutError("timed out")
        with pytest.raises(TimeoutError):
            await service.query_catalog("gaia", ra=10.0, dec=41.0)

    async def test_connection_error(self, service: CatalogService, mock_vizier) -> None:
        mock_vizier.query_catalog.side_effect = ConnectionError("refused")
        with pytest.raises(ConnectionError):
            await service.query_catalog("gaia", ra=10.0, dec=41.0)

    async def test_simbad_error(self, service: CatalogService, mock_vizier) -> None:
        from backend.shared.data_sources.vizier import SimbadError

        mock_vizier.resolve_object_name.side_effect = SimbadError("unavailable")
        with pytest.raises(SimbadError):
            await service.resolve_object("M31")


# -- Save query history (typed methods) ----------------------------------------


class TestSaveHistory:
    async def test_save_single_query_history(
        self, test_session: AsyncSession, mock_vizier, mock_cache, user_id: uuid.UUID
    ) -> None:
        svc = CatalogService(
            vizier=mock_vizier,
            cache=mock_cache,
            db=test_session,
        )
        entry = await svc.save_single_query_history(
            user_id=user_id,
            catalog_name="gaia",
            ra=10.0,
            dec=41.0,
            query_params={"ra": 10.0},
            result_count=42,
        )
        assert entry.id is not None
        assert entry.result_count == 42
        assert entry.catalog_type == "single"
        assert entry.display_label == "gaia @ RA=10.00 Dec=41.00"
        assert entry.result_summary == {"count": 42, "catalog": "gaia"}

    async def test_save_multi_query_history(
        self, test_session: AsyncSession, mock_vizier, mock_cache, user_id: uuid.UUID
    ) -> None:
        svc = CatalogService(
            vizier=mock_vizier,
            cache=mock_cache,
            db=test_session,
        )
        entry = await svc.save_multi_query_history(
            user_id=user_id,
            catalogs=["gaia", "2mass"],
            ra=10.0,
            dec=41.0,
            query_params={"ra": 10.0, "catalogs": ["gaia", "2mass"]},
            result_count=15,
        )
        assert entry.catalog_type == "multi"
        assert entry.display_label == "Multi (gaia,2mass) @ RA=10.00 Dec=41.00"
        assert entry.result_summary == {"count": 15, "catalogs": ["gaia", "2mass"]}

    async def test_save_crossmatch_history(
        self, test_session: AsyncSession, mock_vizier, mock_cache, user_id: uuid.UUID
    ) -> None:
        svc = CatalogService(
            vizier=mock_vizier,
            cache=mock_cache,
            db=test_session,
        )
        entry = await svc.save_crossmatch_history(
            user_id=user_id,
            ra=10.0,
            dec=41.0,
            query_params={"ra": 10.0, "max_sep_arcsec": 2.0},
            result_count=7,
            max_sep_arcsec=2.0,
        )
        assert entry.catalog_type == "crossmatch"
        assert entry.display_label == "Crossmatch @ RA=10.00 Dec=41.00"
        assert entry.result_summary == {"count": 7, "max_sep_arcsec": 2.0}


# -- FIFO archival -------------------------------------------------------------


class TestFIFOArchival:
    """Tests for FIFO archival logic in typed save methods."""

    async def test_insert_under_limit(
        self, test_session: AsyncSession, mock_vizier, mock_cache, user_id: uuid.UUID
    ) -> None:
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        entry = await svc.save_single_query_history(
            user_id=user_id,
            catalog_name="gaia",
            ra=10.0,
            dec=41.0,
            query_params={},
            result_count=1,
        )
        assert entry.is_archived is False

    async def test_archives_oldest_non_favorite_at_limit(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
        user_id: uuid.UUID,
    ) -> None:
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create exactly 50 entries (max_active default)
        entries = []
        for i in range(50):
            e = QueryHistory(
                user_id=user_id,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=i,
                display_label=f"q{i}",
                created_at=base_time + timedelta(minutes=i),
            )
            test_session.add(e)
            entries.append(e)
        await test_session.commit()

        # Insert a 51st entry -- should archive the oldest (q0)
        new_entry = await svc.save_single_query_history(
            user_id=user_id,
            catalog_name="gaia",
            ra=10.0,
            dec=41.0,
            query_params={},
            result_count=99,
        )
        assert new_entry.is_archived is False

        # Verify the oldest entry is archived
        await test_session.refresh(entries[0])
        assert entries[0].is_archived is True

        # The second entry should not be archived
        await test_session.refresh(entries[1])
        assert entries[1].is_archived is False

    async def test_favorites_never_archived(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
        user_id: uuid.UUID,
    ) -> None:
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create 50 entries: oldest one is favorite
        for i in range(50):
            e = QueryHistory(
                user_id=user_id,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=i,
                display_label=f"q{i}",
                created_at=base_time + timedelta(minutes=i),
                is_favorite=(i == 0),  # oldest is favorite
            )
            test_session.add(e)
        await test_session.commit()

        # Insert 51st -- should archive q1 (second oldest, not q0 which is favorite)
        await svc.save_single_query_history(
            user_id=user_id,
            catalog_name="gaia",
            ra=10.0,
            dec=41.0,
            query_params={},
            result_count=99,
        )

        result = await test_session.execute(
            select(QueryHistory).where(
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived.is_(True),
            )
        )
        archived = result.scalars().all()
        assert len(archived) == 1
        assert archived[0].display_label == "q1"  # NOT q0 (favorite)

    async def test_conflict_when_all_favorites(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
        user_id: uuid.UUID,
    ) -> None:
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create 50 entries, all favorites
        for i in range(50):
            e = QueryHistory(
                user_id=user_id,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=i,
                display_label=f"q{i}",
                created_at=base_time + timedelta(minutes=i),
                is_favorite=True,
            )
            test_session.add(e)
        await test_session.commit()

        with pytest.raises(ConflictError):
            await svc.save_single_query_history(
                user_id=user_id,
                catalog_name="gaia",
                ra=10.0,
                dec=41.0,
                query_params={},
                result_count=99,
            )

    async def test_archival_order_respects_created_at(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
        user_id: uuid.UUID,
    ) -> None:
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create 50 entries
        for i in range(50):
            e = QueryHistory(
                user_id=user_id,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=i,
                display_label=f"q{i}",
                created_at=base_time + timedelta(minutes=i),
            )
            test_session.add(e)
        await test_session.commit()

        # Insert 2 more entries -- should archive q0 then q1
        await svc.save_single_query_history(
            user_id=user_id,
            catalog_name="gaia",
            ra=10.0,
            dec=41.0,
            query_params={},
            result_count=100,
        )
        await svc.save_single_query_history(
            user_id=user_id,
            catalog_name="gaia",
            ra=10.0,
            dec=41.0,
            query_params={},
            result_count=101,
        )

        result = await test_session.execute(
            select(QueryHistory)
            .where(QueryHistory.user_id == user_id, QueryHistory.is_archived == True)  # noqa: E712
            .order_by(QueryHistory.created_at.asc())
        )
        archived = result.scalars().all()
        assert len(archived) == 2
        assert archived[0].display_label == "q0"
        assert archived[1].display_label == "q1"


# -- query_catalog_dataframe --------------------------------------------------


class TestQueryCatalogDataframe:
    async def test_returns_dataframe(self, service, mock_vizier):
        df = _make_gaia_df(3)
        mock_vizier.query_catalog = AsyncMock(return_value=df)
        result = await service.query_catalog_dataframe("gaia", ra=10.0, dec=41.0, radius=0.1)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 3

    async def test_unknown_catalog_raises(self, service):
        with pytest.raises(NotFoundError, match="Unknown catalog"):
            await service.query_catalog_dataframe("nonexistent", ra=10.0, dec=41.0)

    async def test_empty_result_returns_empty_df(self, service, mock_vizier):
        mock_vizier.query_catalog = AsyncMock(return_value=None)
        result = await service.query_catalog_dataframe("gaia", ra=10.0, dec=41.0)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

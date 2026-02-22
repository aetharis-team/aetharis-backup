"""Tests for CatalogService -- catalog queries, crossmatch, LLM, history."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import ConflictError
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
    llm.get_status.return_value = {
        "available": True,
        "provider": "local",
        "model": "qwen2.5",
    }
    return llm


@pytest.fixture
def service(mock_vizier, mock_cache, mock_llm):
    """CatalogService with all mocked dependencies."""
    return CatalogService(
        vizier=mock_vizier,
        cache=mock_cache,
        db=AsyncMock(),
        llm=mock_llm,
    )


@pytest.fixture
def service_no_llm(mock_vizier, mock_cache):
    """CatalogService without LLM."""
    return CatalogService(
        vizier=mock_vizier,
        cache=mock_cache,
        db=AsyncMock(),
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


# -- Sanitization -----------------------------------------------------------


class TestSanitization:
    def test_sanitize_object_name(self, service: CatalogService):
        assert service._sanitize_object_name("M 31") == "M 31"

    def test_sanitize_control_chars(self, service: CatalogService):
        assert service._sanitize_object_name("M\x0031") == "M31"

    def test_sanitize_too_long(self, service: CatalogService):
        long_name = "x" * 300
        assert len(service._sanitize_object_name(long_name)) == 200

    def test_sanitize_whitespace(self, service: CatalogService):
        assert service._sanitize_object_name("  M  31  ") == "M 31"


# -- Catalog listing --------------------------------------------------------


class TestListCatalogs:
    @pytest.mark.anyio
    async def test_returns_dict(self, service: CatalogService):
        catalogs = await service.list_catalogs()
        assert isinstance(catalogs, dict)
        assert "gaia" in catalogs
        assert len(catalogs) == 9

    @pytest.mark.anyio
    async def test_catalog_has_name_field(self, service: CatalogService):
        catalogs = await service.list_catalogs()
        for cat_info in catalogs.values():
            assert "name" in cat_info


# -- Object resolution ------------------------------------------------------


class TestResolveObject:
    @pytest.mark.anyio
    async def test_resolve_known_object(self, service: CatalogService, mock_vizier):
        mock_vizier.resolve_object_name.return_value = {
            "name": "M31",
            "ra": 10.6847,
            "dec": 41.2687,
        }
        result = await service.resolve_object("M31")
        assert result is not None
        assert result["name"] == "M31"

    @pytest.mark.anyio
    async def test_resolve_unknown_returns_none(self, service: CatalogService, mock_vizier):
        mock_vizier.resolve_object_name.return_value = None
        result = await service.resolve_object("nonexistent_xyz")
        assert result is None

    @pytest.mark.anyio
    async def test_resolve_sanitizes_name(self, service: CatalogService, mock_vizier):
        mock_vizier.resolve_object_name.return_value = None
        await service.resolve_object("M\x0031")
        mock_vizier.resolve_object_name.assert_called_once_with("M31")


# -- Individual catalog queries ---------------------------------------------


class TestQueryCatalog:
    @pytest.mark.anyio
    async def test_query_gaia(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = _make_gaia_df()
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 5
        assert result["catalog"] == "gaia"

    @pytest.mark.anyio
    async def test_query_2mass(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = _make_2mass_df()
        result = await service.query_catalog("2mass", ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 3

    @pytest.mark.anyio
    async def test_query_sdss(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "sdss_g": [15.0], "catalog": ["sdss"]}
        )
        result = await service.query_catalog("sdss", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_allwise(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "w1_mag": [12.0], "catalog": ["allwise"]}
        )
        result = await service.query_catalog("allwise", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_panstarrs(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "ps_g": [14.0], "catalog": ["panstarrs"]}
        )
        result = await service.query_catalog("panstarrs", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_galex(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "fuv_mag": [18.0], "catalog": ["galex"]}
        )
        result = await service.query_catalog("galex", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_apass(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "apass_v": [11.0], "catalog": ["apass"]}
        )
        result = await service.query_catalog("apass", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_hipparcos(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "hip_vmag": [5.0], "catalog": ["hipparcos"]}
        )
        result = await service.query_catalog("hipparcos", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_rosat(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame(
            {"ra": [10.0], "dec": [41.0], "xray_count": [0.5], "catalog": ["rosat"]}
        )
        result = await service.query_catalog("rosat", ra=10.0, dec=41.0)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_query_empty_result(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame()
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 0

    @pytest.mark.anyio
    async def test_query_invalid_catalog(self, service: CatalogService):
        result = await service.query_catalog("invalid_cat", ra=10.0, dec=41.0)
        assert result["success"] is False

    @pytest.mark.anyio
    async def test_query_with_offset(self, service: CatalogService, mock_vizier):
        df = _make_gaia_df(n=10)
        mock_vizier.query_catalog.return_value = df
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0, offset=5)
        assert result["count"] == 5

    @pytest.mark.anyio
    async def test_nan_replaced_in_response(self, service: CatalogService, mock_vizier):
        df = pd.DataFrame({"ra": [10.0], "dec": [float("nan")], "catalog": ["gaia"]})
        mock_vizier.query_catalog.return_value = df
        result = await service.query_catalog("gaia", ra=10.0, dec=41.0)
        assert result["data"][0]["dec"] == ""


# -- Multi-catalog -----------------------------------------------------------


class TestQueryMulti:
    @pytest.mark.anyio
    async def test_multi_returns_merged(self, service: CatalogService, mock_vizier):
        mock_vizier.query_multiple_catalogs.return_value = {
            "gaia": _make_gaia_df(3),
            "2mass": _make_2mass_df(2),
        }
        result = await service.query_multi(catalogs=["gaia", "2mass"], ra=10.0, dec=41.0)
        assert result["success"] is True
        assert result["count"] == 5

    @pytest.mark.anyio
    async def test_multi_empty(self, service: CatalogService, mock_vizier):
        mock_vizier.query_multiple_catalogs.return_value = {}
        result = await service.query_multi(catalogs=["gaia"], ra=10.0, dec=41.0)
        assert result["count"] == 0


# -- Crossmatch --------------------------------------------------------------


class TestCrossmatch:
    @pytest.mark.anyio
    async def test_crossmatch_calls_vizier(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = _make_gaia_df(3)
        result = await service.crossmatch(ra=10.0, dec=41.0, include_2mass=True)
        assert result["success"] is True

    @pytest.mark.anyio
    async def test_crossmatch_empty_base(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.return_value = pd.DataFrame()
        result = await service.crossmatch(ra=10.0, dec=41.0)
        assert result["count"] == 0


# -- LLM status/interpretation -----------------------------------------------


class TestLLMStatus:
    @pytest.mark.anyio
    async def test_llm_available(self, service: CatalogService):
        status = await service.get_llm_status()
        assert status["available"] is True
        assert status["provider"] == "local"

    @pytest.mark.anyio
    async def test_llm_not_configured(self, service_no_llm: CatalogService):
        status = await service_no_llm.get_llm_status()
        assert status["available"] is False


class TestInterpretAnomaly:
    @pytest.mark.anyio
    async def test_interpret_calls_llm(self, service: CatalogService, mock_llm):
        anomaly = {"type": "photometric", "sigma": 5.0, "source_id": "123"}
        with patch(
            "backend.modules.cosmic_queries.service.llm_interpret_anomaly",
            new_callable=AsyncMock,
            return_value="Possible variable star",
        ):
            result = await service.interpret_anomaly(anomaly)
            assert result["success"] is True
            assert result["interpretation"] == "Possible variable star"

    @pytest.mark.anyio
    async def test_interpret_no_llm(self, service_no_llm: CatalogService):
        result = await service_no_llm.interpret_anomaly({"type": "test"})
        assert result["success"] is False


# -- Timeouts / errors -------------------------------------------------------


class TestErrors:
    @pytest.mark.anyio
    async def test_timeout_error(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.side_effect = TimeoutError("timed out")
        with pytest.raises(TimeoutError):
            await service.query_catalog("gaia", ra=10.0, dec=41.0)

    @pytest.mark.anyio
    async def test_connection_error(self, service: CatalogService, mock_vizier):
        mock_vizier.query_catalog.side_effect = ConnectionError("refused")
        with pytest.raises(ConnectionError):
            await service.query_catalog("gaia", ra=10.0, dec=41.0)

    @pytest.mark.anyio
    async def test_simbad_error(self, service: CatalogService, mock_vizier):
        from backend.shared.data_sources.vizier import SimbadError

        mock_vizier.resolve_object_name.side_effect = SimbadError("unavailable")
        with pytest.raises(SimbadError):
            await service.resolve_object("M31")


# -- Save query history -------------------------------------------------------


class TestSaveHistory:
    @pytest.mark.anyio
    async def test_save_query_history(self, test_session: AsyncSession, mock_vizier, mock_cache):
        svc = CatalogService(
            vizier=mock_vizier,
            cache=mock_cache,
            db=test_session,
        )
        entry = await svc.save_query_history(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={"ra": 10.0},
            result_count=42,
            display_label="Gaia query",
        )
        assert entry.id is not None
        assert entry.result_count == 42

    @pytest.mark.anyio
    async def test_save_history_with_summary(
        self, test_session: AsyncSession, mock_vizier, mock_cache
    ):
        svc = CatalogService(
            vizier=mock_vizier,
            cache=mock_cache,
            db=test_session,
        )
        summary = {"mag_range": [8.0, 16.0]}
        entry = await svc.save_query_history(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=10,
            display_label="test",
            result_summary=summary,
        )
        assert entry.result_summary == summary


# -- FIFO archival -------------------------------------------------------------


class TestFIFOArchival:
    """Tests for FIFO archival logic in save_query_history."""

    @pytest.mark.anyio
    async def test_insert_under_limit(self, test_session: AsyncSession, mock_vizier, mock_cache):
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        uid = uuid.uuid4()
        entry = await svc.save_query_history(
            user_id=uid,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=1,
            display_label="q1",
        )
        assert entry.is_archived is False

    @pytest.mark.anyio
    async def test_archives_oldest_non_favorite_at_limit(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
    ):
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        uid = uuid.uuid4()
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create exactly 50 entries (max_active default)
        entries = []
        for i in range(50):
            e = QueryHistory(
                user_id=uid,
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
        new_entry = await svc.save_query_history(
            user_id=uid,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=99,
            display_label="q50",
        )
        assert new_entry.is_archived is False

        # Verify the oldest entry is archived
        await test_session.refresh(entries[0])
        assert entries[0].is_archived is True

        # The second entry should not be archived
        await test_session.refresh(entries[1])
        assert entries[1].is_archived is False

    @pytest.mark.anyio
    async def test_favorites_never_archived(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
    ):
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        uid = uuid.uuid4()
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create 50 entries: oldest one is favorite
        for i in range(50):
            e = QueryHistory(
                user_id=uid,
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
        await svc.save_query_history(
            user_id=uid,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=99,
            display_label="q50",
        )

        result = await test_session.execute(
            select(QueryHistory).where(
                QueryHistory.user_id == uid,
                QueryHistory.is_archived.is_(True),
            )
        )
        archived = result.scalars().all()
        assert len(archived) == 1
        assert archived[0].display_label == "q1"  # NOT q0 (favorite)

    @pytest.mark.anyio
    async def test_conflict_when_all_favorites(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
    ):
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        uid = uuid.uuid4()
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create 50 entries, all favorites
        for i in range(50):
            e = QueryHistory(
                user_id=uid,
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
            await svc.save_query_history(
                user_id=uid,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=99,
                display_label="q50",
            )

    @pytest.mark.anyio
    async def test_archival_order_respects_created_at(
        self,
        test_session: AsyncSession,
        mock_vizier,
        mock_cache,
    ):
        svc = CatalogService(vizier=mock_vizier, cache=mock_cache, db=test_session)
        uid = uuid.uuid4()
        base_time = datetime(2025, 1, 1, tzinfo=UTC)

        # Create 50 entries
        for i in range(50):
            e = QueryHistory(
                user_id=uid,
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
        await svc.save_query_history(
            user_id=uid,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=100,
            display_label="q50",
        )
        await svc.save_query_history(
            user_id=uid,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=101,
            display_label="q51",
        )

        result = await test_session.execute(
            select(QueryHistory)
            .where(QueryHistory.user_id == uid, QueryHistory.is_archived == True)  # noqa: E712
            .order_by(QueryHistory.created_at.asc())
        )
        archived = result.scalars().all()
        assert len(archived) == 2
        assert archived[0].display_label == "q0"
        assert archived[1].display_label == "q1"

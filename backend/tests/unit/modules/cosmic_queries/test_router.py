"""Tests for Cosmic Queries router and module registration."""

from __future__ import annotations

from collections.abc import AsyncGenerator  # noqa: TC003
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.base_module import ModuleTier
from backend.core.config import get_settings
from backend.core.security import create_access_token
from backend.modules.cosmic_queries.models import QueryHistory

MODULE_PREFIX = "/api/v1/modules/cosmic-queries"


@pytest.fixture
def cq_app(test_engine: AsyncEngine, _truncate_tables: None) -> FastAPI:
    """App with CosmicQueriesModule registered and deps overridden."""
    from backend.core.deps import get_cache, get_db
    from backend.core.module_registry import ModuleRegistry
    from backend.modules.cosmic_queries import CosmicQueriesModule

    fresh_registry = ModuleRegistry()
    fresh_registry.register(CosmicQueriesModule())

    app = FastAPI()

    from backend.core.exceptions import install_exception_handlers

    install_exception_handlers(app)

    fresh_registry.mount_routes(app)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    from fakeredis.aioredis import FakeRedis

    from backend.shared.cache import RedisCache

    test_cache = RedisCache(redis=FakeRedis(), prefix="test")

    async def override_get_cache():
        return test_cache

    from backend.shared.llm.client import get_lms_client, get_on_client_lost

    async def override_get_lms_client():
        return None

    def override_get_on_client_lost():
        return lambda: None

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache
    app.dependency_overrides[get_lms_client] = override_get_lms_client
    app.dependency_overrides[get_on_client_lost] = override_get_on_client_lost

    return app


@pytest.fixture
async def cq_client(cq_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=cq_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def cq_auth_headers(test_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(test_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


# -- Module manifest ---------------------------------------------------------


class TestModuleManifest:
    def test_manifest_name(self) -> None:
        from backend.modules.cosmic_queries import CosmicQueriesModule

        m = CosmicQueriesModule()
        assert m.manifest.name == "cosmic_queries"

    def test_manifest_tier(self):
        from backend.modules.cosmic_queries import CosmicQueriesModule

        m = CosmicQueriesModule()
        assert m.manifest.tier == ModuleTier.FREE

    def test_manifest_version(self):
        from backend.modules.cosmic_queries import CosmicQueriesModule

        m = CosmicQueriesModule()
        assert m.manifest.version

    def test_prefix(self):
        from backend.modules.cosmic_queries import CosmicQueriesModule

        m = CosmicQueriesModule()
        assert m.prefix == "/cosmic-queries"


class TestModuleRegistration:
    def test_register_in_registry(self):
        from backend.core.module_registry import ModuleRegistry
        from backend.modules.cosmic_queries import CosmicQueriesModule

        reg = ModuleRegistry()
        mod = CosmicQueriesModule()
        reg.register(mod)
        assert reg.get("cosmic_queries") is mod


# -- Endpoint auth -----------------------------------------------------------


class TestAuthRequired:
    async def test_catalogs_no_auth_401(self, cq_client: AsyncClient) -> None:
        resp = await cq_client.get(f"{MODULE_PREFIX}/catalogs")
        assert resp.status_code == 401

    async def test_resolve_no_auth_401(self, cq_client: AsyncClient) -> None:
        resp = await cq_client.get(f"{MODULE_PREFIX}/resolve/M31")
        assert resp.status_code == 401

    async def test_query_no_auth_401(self, cq_client: AsyncClient) -> None:
        resp = await cq_client.get(f"{MODULE_PREFIX}/query/gaia?ra=10&dec=41")
        assert resp.status_code == 401

    async def test_anomalies_no_auth_401(self, cq_client: AsyncClient) -> None:
        resp = await cq_client.post(f"{MODULE_PREFIX}/anomalies", json={"data": []})
        assert resp.status_code == 401


# -- Catalog endpoints -------------------------------------------------------


class TestCatalogEndpoints:
    async def test_list_catalogs(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(f"{MODULE_PREFIX}/catalogs", headers=cq_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "catalogs" in data
        assert "gaia" in data["catalogs"]

    async def test_resolve_object(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        with patch.object(
            __import__(
                "backend.shared.data_sources.vizier", fromlist=["VizierSource"]
            ).VizierSource,
            "resolve_object_name",
            new_callable=AsyncMock,
            return_value=None,
        ):
            resp = await cq_client.get(
                f"{MODULE_PREFIX}/resolve/M31",
                headers=cq_auth_headers,
            )
            assert resp.status_code == 404

    async def test_query_catalog(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/query/gaia?ra=10&dec=41",
            headers=cq_auth_headers,
        )
        # Returns 200 with data (may be empty from mock)
        assert resp.status_code == 200

    async def test_query_catalog_saves_history(
        self, cq_client: AsyncClient, cq_auth_headers
    ) -> None:
        """CQ-4 regression: queries must save to history."""
        await cq_client.get(
            f"{MODULE_PREFIX}/query/gaia?ra=10&dec=41",
            headers=cq_auth_headers,
        )
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/history",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        history = resp.json()
        assert len(history) >= 1
        assert history[0]["catalog_type"] == "single"

    async def test_query_invalid_catalog(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/query/invalid_xyz?ra=10&dec=41",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 404
        assert "Unknown catalog" in resp.json()["detail"]

    async def test_query_multi(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/query/multi?ra=10&dec=41&catalogs=gaia&catalogs=2mass",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200

    async def test_crossmatch(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/crossmatch?ra=10&dec=41",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200


# -- Natural language interpretation -----------------------------------------


class TestInterpretQueryEndpoint:
    async def test_interpret_no_auth_401(self, cq_client: AsyncClient) -> None:
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/query/interpret",
            json={"query": "bright stars near M31"},
        )
        assert resp.status_code == 401

    async def test_interpret_valid_200(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/query/interpret",
            json={"query": "stars near M31"},
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "success" in data
        assert "intent" in data

    async def test_interpret_empty_string_422(
        self, cq_client: AsyncClient, cq_auth_headers
    ) -> None:
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/query/interpret",
            json={"query": ""},
            headers=cq_auth_headers,
        )
        assert resp.status_code == 422

    async def test_interpret_with_accept_language_fr(
        self, cq_client: AsyncClient, cq_auth_headers
    ) -> None:
        """#541: Accept-Language header is accepted and does not break the endpoint."""
        headers = {**cq_auth_headers, "Accept-Language": "fr"}
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/query/interpret",
            json={"query": "stars near M31"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    async def test_interpret_without_accept_language_defaults_to_en(
        self, cq_client: AsyncClient, cq_auth_headers
    ) -> None:
        """#541: Missing Accept-Language falls back to 'en' (no error)."""
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/query/interpret",
            json={"query": "stars near M31"},
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True


# -- Anomaly endpoints -------------------------------------------------------


class TestAnomalyEndpoints:
    async def test_detect_anomalies(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/anomalies",
            json={
                "data": [
                    {"source_id": "s1", "phot_g_mean_mag": 12.0, "bp_rp": -2.0},
                ],
                "sigma_threshold": 2.0,
            },
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    async def test_interpret_anomaly(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/anomalies/interpret",
            json={"anomaly": {"type": "photometric", "sigma": 5.0}},
            headers=cq_auth_headers,
        )
        # May succeed or fail depending on LLM config
        assert resp.status_code == 200

    async def test_interpret_anomaly_with_accept_language_fr(
        self, cq_client: AsyncClient, cq_auth_headers
    ) -> None:
        """#541: Accept-Language header is forwarded to the anomaly interpret endpoint."""
        headers = {**cq_auth_headers, "Accept-Language": "fr"}
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/anomalies/interpret",
            json={"anomaly": {"type": "photometric", "sigma": 5.0}},
            headers=headers,
        )
        assert resp.status_code == 200


# -- LLM endpoint ------------------------------------------------------------


class TestLLMEndpoints:
    async def test_llm_status(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/llm/status",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "available" in data


# -- History / saved queries -------------------------------------------------


class TestHistoryEndpoints:
    async def test_get_history_empty(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/history",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_saved_queries_empty(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/saved-queries",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_create_saved_query(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/saved-queries",
            json={"name": "bright stars", "query_params": {"ra": 10.0}},
            headers=cq_auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "bright stars"

    async def test_delete_saved_query(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        # Create first
        resp = await cq_client.post(
            f"{MODULE_PREFIX}/saved-queries",
            json={"name": "to_delete", "query_params": {}},
            headers=cq_auth_headers,
        )
        sq_id = resp.json()["id"]

        # Delete
        resp = await cq_client.delete(
            f"{MODULE_PREFIX}/saved-queries/{sq_id}",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 204

    async def test_get_history_excludes_archived(
        self,
        cq_client: AsyncClient,
        cq_auth_headers,
        test_user,
        test_session: AsyncSession,
    ) -> None:
        # Insert active + archived entries directly in DB
        test_session.add(
            QueryHistory(
                user_id=test_user.id,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=1,
                display_label="active",
                is_archived=False,
            )
        )
        test_session.add(
            QueryHistory(
                user_id=test_user.id,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=2,
                display_label="archived",
                is_archived=True,
            )
        )
        await test_session.commit()

        resp = await cq_client.get(
            f"{MODULE_PREFIX}/history",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["display_label"] == "active"

    async def test_toggle_favorite_excludes_archived(
        self,
        cq_client: AsyncClient,
        cq_auth_headers,
        test_user,
        test_session: AsyncSession,
    ) -> None:
        entry = QueryHistory(
            user_id=test_user.id,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=1,
            display_label="archived",
            is_archived=True,
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)

        resp = await cq_client.post(
            f"{MODULE_PREFIX}/history/{entry.id}/favorite",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 404

    async def test_regression_ISSUE24B_history_pagination(
        self,
        cq_client: AsyncClient,
        cq_auth_headers,
        test_user,
        test_session: AsyncSession,
    ) -> None:
        """ISSUE-24-B: GET /history must accept limit and offset query params."""
        for i in range(5):
            test_session.add(
                QueryHistory(
                    user_id=test_user.id,
                    catalog_type="single",
                    catalog_name="gaia",
                    query_params={},
                    result_count=i,
                    display_label=f"entry_{i}",
                    is_archived=False,
                )
            )
        await test_session.commit()

        resp_all = await cq_client.get(
            f"{MODULE_PREFIX}/history?limit=100&offset=0",
            headers=cq_auth_headers,
        )
        assert resp_all.status_code == 200
        assert len(resp_all.json()) == 5

        resp_page = await cq_client.get(
            f"{MODULE_PREFIX}/history?limit=2&offset=0",
            headers=cq_auth_headers,
        )
        assert resp_page.status_code == 200
        assert len(resp_page.json()) == 2

        resp_offset = await cq_client.get(
            f"{MODULE_PREFIX}/history?limit=2&offset=3",
            headers=cq_auth_headers,
        )
        assert resp_offset.status_code == 200
        assert len(resp_offset.json()) == 2


# -- Export endpoints --------------------------------------------------------


class TestExportEndpoints:
    async def test_export_no_auth_401(self, cq_client: AsyncClient) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/export/csv?catalog_name=gaia&ra=10&dec=41&radius=0.1",
        )
        assert resp.status_code == 401

    async def test_export_csv(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/export/csv?catalog_name=gaia&ra=10&dec=41&radius=0.1",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/csv")
        assert "attachment" in resp.headers.get("content-disposition", "")
        # Should contain comment lines
        text = resp.text
        assert text.startswith("#")

    async def test_export_votable(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/export/votable?catalog_name=gaia&ra=10&dec=41&radius=0.1",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 200
        assert "votable" in resp.headers["content-type"]
        assert "attachment" in resp.headers.get("content-disposition", "")

    async def test_export_invalid_format(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/export/json?catalog_name=gaia&ra=10&dec=41&radius=0.1",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 422

    async def test_export_invalid_catalog(self, cq_client: AsyncClient, cq_auth_headers) -> None:
        resp = await cq_client.get(
            f"{MODULE_PREFIX}/export/csv?catalog_name=invalid_xyz&ra=10&dec=41&radius=0.1",
            headers=cq_auth_headers,
        )
        assert resp.status_code == 404
        assert "Unknown catalog" in resp.json()["detail"]

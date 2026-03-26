"""E2E tests for Cosmic Queries module (/api/v1/modules/cosmic-queries/)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

if TYPE_CHECKING:
    from httpx import AsyncClient

pytestmark = pytest.mark.e2e

CQ = "/api/v1/modules/cosmic-queries"


# ---------------------------------------------------------------------------
# Catalogs
# ---------------------------------------------------------------------------


class TestCatalogs:
    async def test_list_catalogs(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{CQ}/catalogs", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "catalogs" in data
        assert isinstance(data["catalogs"], dict)

    async def test_catalogs_no_auth_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(f"{CQ}/catalogs")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Resolve
# ---------------------------------------------------------------------------


class TestResolve:
    async def test_resolve_known_object(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.cosmic_queries.service.CatalogService.resolve_object",
            new_callable=AsyncMock,
            return_value={"name": "M31", "ra": 10.68, "dec": 41.27},
        ):
            resp = await e2e_client.get(f"{CQ}/resolve/M31", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "M31"
        assert "ra" in data
        assert "dec" in data

    async def test_resolve_unknown_404(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.cosmic_queries.service.CatalogService.resolve_object",
            new_callable=AsyncMock,
            return_value=None,
        ):
            resp = await e2e_client.get(
                f"{CQ}/resolve/NONEXISTENT_OBJECT_XYZ", headers=user_headers
            )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Query Interpret (LLM fallback)
# ---------------------------------------------------------------------------


class TestInterpret:
    async def test_interpret_without_llm(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        """Without an LLM backend, interpret should return a fallback (error populated)."""
        resp = await e2e_client.post(
            f"{CQ}/query/interpret",
            headers=user_headers,
            json={"query": "Find galaxies near Andromeda"},
        )
        assert resp.status_code == 200
        data = resp.json()
        # The response has 'success' field -- may be false with error populated
        assert "success" in data


# ---------------------------------------------------------------------------
# Query Multi
# ---------------------------------------------------------------------------


class TestQueryMulti:
    async def test_query_multi_success(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.cosmic_queries.service.CatalogService.query_multi",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "count": 0,
                "total_fetched": 0,
                "is_truncated": False,
                "has_more": False,
                "data": [],
            },
        ):
            resp = await e2e_client.get(
                f"{CQ}/query/multi",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1, "catalogs": ["gaia"]},
                headers=user_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "count" in data
        assert "data" in data

    async def test_query_multi_too_many_catalogs_422(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        cats = [f"cat{i}" for i in range(11)]
        resp = await e2e_client.get(
            f"{CQ}/query/multi",
            params={"ra": 83.63, "dec": 22.01, "catalogs": cats},
            headers=user_headers,
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Query Single Catalog
# ---------------------------------------------------------------------------


class TestQueryCatalog:
    async def test_query_single_catalog(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.cosmic_queries.service.CatalogService.query_catalog",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "count": 1,
                "total_fetched": 1,
                "is_truncated": False,
                "has_more": False,
                "data": [{"source_id": "1"}],
                "catalog": "gaia",
            },
        ):
            resp = await e2e_client.get(
                f"{CQ}/query/gaia",
                params={"ra": 83.63, "dec": 22.01},
                headers=user_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True


# ---------------------------------------------------------------------------
# Crossmatch
# ---------------------------------------------------------------------------


class TestCrossmatch:
    async def test_crossmatch_success(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.modules.cosmic_queries.service.CatalogService.crossmatch",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "count": 0,
                "total_fetched": 0,
                "is_truncated": False,
                "has_more": False,
                "data": [],
            },
        ):
            resp = await e2e_client.get(
                f"{CQ}/crossmatch",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data


# ---------------------------------------------------------------------------
# Anomalies
# ---------------------------------------------------------------------------


class TestAnomalies:
    async def test_detect_anomalies(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        with patch(
            "backend.shared.anomaly.pipeline.AnomalyService.analyze_crossmatch_data",
            return_value={
                "success": True,
                "total_sources": 1,
                "sources_with_anomalies": 0,
                "total_anomalies": 0,
                "anomaly_rate": 0.0,
                "by_type": {},
                "by_severity": {},
                "top_anomalies": [],
                "source_anomalies": {},
            },
        ):
            resp = await e2e_client.post(
                f"{CQ}/anomalies",
                headers=user_headers,
                json={
                    "data": [{"source_id": "test", "ra": 10.0, "dec": 20.0}],
                    "sigma_threshold": 3.0,
                },
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "total_anomalies" in data

    async def test_interpret_anomaly_without_llm(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.post(
            f"{CQ}/anomalies/interpret",
            headers=user_headers,
            json={"anomaly": {"type": "photometric", "severity": "high", "sigma": 5.0}},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "success" in data


# ---------------------------------------------------------------------------
# SED
# ---------------------------------------------------------------------------


class TestSED:
    async def test_build_sed(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        with patch(
            "backend.modules.cosmic_queries.service.CatalogService.build_sed",
            return_value={
                "wavelengths_um": [0.5],
                "fluxes_jy": [1.0],
                "errors_jy": [None],
                "bands": ["V"],
            },
        ):
            resp = await e2e_client.post(
                f"{CQ}/sed",
                headers=user_headers,
                json={"magnitudes": [{"band": "V", "value": 10.5}]},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "wavelengths_um" in data
        assert "fluxes_jy" in data


# ---------------------------------------------------------------------------
# LLM Status
# ---------------------------------------------------------------------------


class TestLLMStatus:
    async def test_llm_status(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        resp = await e2e_client.get(f"{CQ}/llm/status", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "available" in data


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------


class TestHistory:
    async def test_history_empty(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{CQ}/history", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    async def test_history_favorite_nonexistent(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.post(f"{CQ}/history/{fake_id}/favorite", headers=user_headers)
        assert resp.status_code == 404

    async def test_history_delete_nonexistent(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.delete(f"{CQ}/history/{fake_id}", headers=user_headers)
        assert resp.status_code == 404

    async def test_history_rename_nonexistent(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.patch(
            f"{CQ}/history/{fake_id}",
            headers=user_headers,
            json={"display_label": "Renamed"},
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Saved Queries
# ---------------------------------------------------------------------------


class TestSavedQueries:
    async def test_saved_queries_empty(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{CQ}/saved-queries", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    async def test_create_and_delete_saved_query(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        # Create
        resp = await e2e_client.post(
            f"{CQ}/saved-queries",
            headers=user_headers,
            json={
                "name": "My Query",
                "description": "Test saved query",
                "query_params": {"ra": 83.63, "dec": 22.01},
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "My Query"
        query_id = data["id"]

        # Verify in list
        resp = await e2e_client.get(f"{CQ}/saved-queries", headers=user_headers)
        assert resp.status_code == 200
        assert len(resp.json()) == 1

        # Delete
        resp = await e2e_client.delete(f"{CQ}/saved-queries/{query_id}", headers=user_headers)
        assert resp.status_code == 204

    async def test_delete_nonexistent_saved_query(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.delete(f"{CQ}/saved-queries/{fake_id}", headers=user_headers)
        assert resp.status_code == 404

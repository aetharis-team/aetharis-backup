"""E2E tests for Discovery Engine module (/api/v1/modules/discovery-engine/)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

if TYPE_CHECKING:
    from httpx import AsyncClient

pytestmark = pytest.mark.e2e

DE = "/api/v1/modules/discovery-engine"


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------


class TestRules:
    async def test_list_rules_empty(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{DE}/rules", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    async def test_create_rule(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        resp = await e2e_client.post(
            f"{DE}/rules",
            headers=user_headers,
            json={
                "name": "E2E Test Rule",
                "description": "Test rule for E2E",
                "conditions": [{"field": "phot_g_mean_mag", "operator": ">", "value": 15.0}],
                "priority": "medium",
                "tags": ["e2e"],
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "E2E Test Rule"
        assert data["enabled"] is True
        assert "id" in data

    async def test_create_duplicate_rule_409(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        payload = {
            "name": "Dup Rule",
            "conditions": [{"field": "ra", "operator": ">", "value": 10.0}],
        }
        r1 = await e2e_client.post(f"{DE}/rules", headers=user_headers, json=payload)
        assert r1.status_code == 201
        r2 = await e2e_client.post(f"{DE}/rules", headers=user_headers, json=payload)
        assert r2.status_code == 409

    async def test_toggle_rule(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        # Create a rule first
        resp = await e2e_client.post(
            f"{DE}/rules",
            headers=user_headers,
            json={
                "name": "Toggle Me",
                "conditions": [{"field": "dec", "operator": "<", "value": 0}],
            },
        )
        rule_id = resp.json()["id"]

        # Toggle off
        resp = await e2e_client.post(f"{DE}/rules/{rule_id}/toggle", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["enabled"] is False

        # Toggle back on
        resp = await e2e_client.post(f"{DE}/rules/{rule_id}/toggle", headers=user_headers)
        assert resp.status_code == 200
        assert resp.json()["enabled"] is True

    async def test_update_rule(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        # Create
        resp = await e2e_client.post(
            f"{DE}/rules",
            headers=user_headers,
            json={
                "name": "Update Me",
                "conditions": [{"field": "ra", "operator": ">", "value": 0}],
            },
        )
        rule_id = resp.json()["id"]

        # Update
        resp = await e2e_client.patch(
            f"{DE}/rules/{rule_id}",
            headers=user_headers,
            json={
                "name": "Updated Name",
                "conditions": [{"field": "ra", "operator": ">=", "value": 5.0}],
                "priority": "high",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Updated Name"
        assert data["priority"] == "high"

    async def test_delete_rule(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        resp = await e2e_client.post(
            f"{DE}/rules",
            headers=user_headers,
            json={
                "name": "Delete Me",
                "conditions": [{"field": "ra", "operator": ">", "value": 0}],
            },
        )
        rule_id = resp.json()["id"]

        resp = await e2e_client.delete(f"{DE}/rules/{rule_id}", headers=user_headers)
        assert resp.status_code == 204

    async def test_rules_no_auth_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(f"{DE}/rules")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Scan
# ---------------------------------------------------------------------------


class TestScan:
    async def test_scan_region(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        with patch(
            "backend.modules.discovery_engine.service.DiscoveryService.scan_region",
            new_callable=AsyncMock,
            return_value={
                "sources_scanned": 10,
                "anomalies_found": 2,
                "pois_found": 1,
                "pois": [],
            },
        ):
            resp = await e2e_client.post(
                f"{DE}/scan",
                headers=user_headers,
                json={"ra": 83.63, "dec": 22.01, "radius_deg": 0.1},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "sources_scanned" in data


# ---------------------------------------------------------------------------
# POIs
# ---------------------------------------------------------------------------


class TestPOIs:
    async def test_list_pois_empty(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{DE}/pois", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["pois"] == []

    async def test_get_poi_nonexistent_404(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.get(f"{DE}/pois/{fake_id}", headers=user_headers)
        assert resp.status_code == 404

    async def test_batch_create_pois(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        # Create a rule first (needed for rule_id)
        rule_resp = await e2e_client.post(
            f"{DE}/rules",
            headers=user_headers,
            json={
                "name": "Batch Rule",
                "conditions": [{"field": "ra", "operator": ">", "value": 0}],
            },
        )
        rule_id = rule_resp.json()["id"]

        with patch(
            "backend.modules.discovery_engine.service.DiscoveryService.batch_create_pois",
            new_callable=AsyncMock,
            return_value={"success": True, "created": 1, "failed": 0, "errors": []},
        ):
            resp = await e2e_client.post(
                f"{DE}/pois/batch",
                headers=user_headers,
                json={
                    "pois": [
                        {
                            "source_id": "SRC001",
                            "ra": 83.63,
                            "dec": 22.01,
                            "rule_id": rule_id,
                            "rule_name": "Batch Rule",
                            "score": 75.0,
                        }
                    ]
                },
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True

    async def test_update_poi_status_nonexistent_404(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.post(
            f"{DE}/pois/{fake_id}/status",
            headers=user_headers,
            json={"status": "reviewed"},
        )
        assert resp.status_code == 404

    async def test_interpret_poi_nonexistent_404(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.post(f"{DE}/pois/{fake_id}/interpret", headers=user_headers)
        assert resp.status_code == 404

    async def test_delete_poi_nonexistent_404(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        fake_id = str(uuid.uuid4())
        resp = await e2e_client.delete(f"{DE}/pois/{fake_id}", headers=user_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------


class TestStats:
    async def test_stats(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        resp = await e2e_client.get(f"{DE}/stats", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "total" in data
        assert "by_status" in data
        assert "avg_score" in data
        assert "rules" in data

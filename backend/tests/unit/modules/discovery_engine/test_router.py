"""Tests for Discovery Engine router and module registration."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.exc import IntegrityError

from backend.core.base_module import ModuleTier

if TYPE_CHECKING:
    from fastapi import FastAPI
    from httpx import AsyncClient

MODULE_PREFIX = "/api/v1/modules/discovery-engine"


# -- Module manifest ---------------------------------------------------------


class TestModuleManifest:
    def test_manifest_name(self):
        from backend.modules.discovery_engine import DiscoveryEngineModule

        m = DiscoveryEngineModule()
        assert m.manifest.name == "discovery_engine"

    def test_manifest_display_name(self):
        from backend.modules.discovery_engine import DiscoveryEngineModule

        m = DiscoveryEngineModule()
        assert m.manifest.display_name == "Discovery Engine"

    def test_manifest_tier(self):
        from backend.modules.discovery_engine import DiscoveryEngineModule

        m = DiscoveryEngineModule()
        assert m.manifest.tier == ModuleTier.FREE

    def test_manifest_version(self):
        from backend.modules.discovery_engine import DiscoveryEngineModule

        m = DiscoveryEngineModule()
        assert m.manifest.version == "0.9.0"

    def test_prefix(self):
        from backend.modules.discovery_engine import DiscoveryEngineModule

        m = DiscoveryEngineModule()
        assert m.prefix == "/discovery-engine"


class TestModuleRegistration:
    def test_register_in_registry(self):
        from backend.core.module_registry import ModuleRegistry
        from backend.modules.discovery_engine import DiscoveryEngineModule

        reg = ModuleRegistry()
        mod = DiscoveryEngineModule()
        reg.register(mod)
        assert reg.get("discovery_engine") is mod

    def test_registered_in_main(self):
        from backend.main import registry

        assert registry.get("discovery_engine") is not None


# -- Auth required -----------------------------------------------------------


class TestAuthRequired:
    async def test_rules_no_auth_401(self, de_client: AsyncClient) -> None:
        resp = await de_client.get(f"{MODULE_PREFIX}/rules")
        assert resp.status_code == 401

    async def test_pois_no_auth_401(self, de_client: AsyncClient) -> None:
        resp = await de_client.get(f"{MODULE_PREFIX}/pois")
        assert resp.status_code == 401

    async def test_scan_no_auth_401(self, de_client: AsyncClient) -> None:
        resp = await de_client.post(f"{MODULE_PREFIX}/scan", json={"target": "M31"})
        assert resp.status_code == 401

    async def test_stats_no_auth_401(self, de_client: AsyncClient) -> None:
        resp = await de_client.get(f"{MODULE_PREFIX}/stats")
        assert resp.status_code == 401

    async def test_create_rule_no_auth_401(self, de_client: AsyncClient) -> None:
        resp = await de_client.post(f"{MODULE_PREFIX}/rules", json={})
        assert resp.status_code == 401

    async def test_delete_poi_no_auth_401(self, de_client: AsyncClient) -> None:
        resp = await de_client.delete(f"{MODULE_PREFIX}/pois/00000000-0000-0000-0000-000000000001")
        assert resp.status_code == 401


# -- Rules endpoints ---------------------------------------------------------


class TestRulesEndpoints:
    async def test_list_rules_empty(self, de_client: AsyncClient, de_auth_headers) -> None:
        resp = await de_client.get(f"{MODULE_PREFIX}/rules", headers=de_auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_create_rule(self, de_client: AsyncClient, de_auth_headers) -> None:
        resp = await de_client.post(
            f"{MODULE_PREFIX}/rules",
            json={
                "name": "test_rule",
                "conditions": [
                    {"field": "bp_rp", "operator": ">", "value": 3.0},
                ],
                "priority": "high",
                "tags": ["test"],
            },
            headers=de_auth_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "test_rule"
        assert data["priority"] == "high"
        assert data["enabled"] is True
        assert data["is_preset"] is False

    async def test_create_and_list_rule(self, de_client: AsyncClient, de_auth_headers) -> None:
        await de_client.post(
            f"{MODULE_PREFIX}/rules",
            json={
                "name": "my_rule",
                "conditions": [{"field": "g_mag", "operator": "<", "value": 10}],
                "priority": "medium",
            },
            headers=de_auth_headers,
        )
        resp = await de_client.get(f"{MODULE_PREFIX}/rules", headers=de_auth_headers)
        assert resp.status_code == 200
        rules = resp.json()
        assert len(rules) == 1
        assert rules[0]["name"] == "my_rule"

    async def test_toggle_rule(self, de_client: AsyncClient, de_auth_headers) -> None:
        create_resp = await de_client.post(
            f"{MODULE_PREFIX}/rules",
            json={
                "name": "toggle_me",
                "conditions": [{"field": "bp_rp", "operator": ">", "value": 1}],
                "priority": "low",
            },
            headers=de_auth_headers,
        )
        rule_id = create_resp.json()["id"]

        resp = await de_client.post(
            f"{MODULE_PREFIX}/rules/{rule_id}/toggle",
            headers=de_auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False

    async def test_toggle_nonexistent_rule_404(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        fake_id = "00000000-0000-0000-0000-000000000099"
        resp = await de_client.post(
            f"{MODULE_PREFIX}/rules/{fake_id}/toggle",
            headers=de_auth_headers,
        )
        assert resp.status_code == 404

    async def test_delete_rule(self, de_client: AsyncClient, de_auth_headers) -> None:
        create_resp = await de_client.post(
            f"{MODULE_PREFIX}/rules",
            json={
                "name": "delete_me",
                "conditions": [{"field": "x", "operator": "==", "value": 1}],
                "priority": "low",
            },
            headers=de_auth_headers,
        )
        rule_id = create_resp.json()["id"]

        resp = await de_client.delete(
            f"{MODULE_PREFIX}/rules/{rule_id}",
            headers=de_auth_headers,
        )
        assert resp.status_code == 204

    async def test_delete_nonexistent_rule_404(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        fake_id = "00000000-0000-0000-0000-000000000099"
        resp = await de_client.delete(
            f"{MODULE_PREFIX}/rules/{fake_id}",
            headers=de_auth_headers,
        )
        assert resp.status_code == 404


# -- POI endpoints -----------------------------------------------------------


class TestPOIEndpoints:
    async def test_list_pois_empty(self, de_client: AsyncClient, de_auth_headers) -> None:
        resp = await de_client.get(f"{MODULE_PREFIX}/pois", headers=de_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["pois"] == []

    async def test_get_poi_not_found(self, de_client: AsyncClient, de_auth_headers) -> None:
        fake_id = "00000000-0000-0000-0000-000000000001"
        resp = await de_client.get(
            f"{MODULE_PREFIX}/pois/{fake_id}",
            headers=de_auth_headers,
        )
        assert resp.status_code == 404

    async def test_delete_poi_not_found(self, de_client: AsyncClient, de_auth_headers) -> None:
        fake_id = "00000000-0000-0000-0000-000000000001"
        resp = await de_client.delete(
            f"{MODULE_PREFIX}/pois/{fake_id}",
            headers=de_auth_headers,
        )
        assert resp.status_code == 404

    async def test_update_status_not_found(self, de_client: AsyncClient, de_auth_headers) -> None:
        fake_id = "00000000-0000-0000-0000-000000000001"
        resp = await de_client.post(
            f"{MODULE_PREFIX}/pois/{fake_id}/status",
            json={"status": "reviewed"},
            headers=de_auth_headers,
        )
        assert resp.status_code == 404

    async def test_interpret_poi_not_found(self, de_client: AsyncClient, de_auth_headers) -> None:
        fake_id = "00000000-0000-0000-0000-000000000001"
        resp = await de_client.post(
            f"{MODULE_PREFIX}/pois/{fake_id}/interpret",
            headers=de_auth_headers,
        )
        assert resp.status_code == 404

    async def test_interpret_poi_with_accept_language_fr(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        """#541: Accept-Language header is accepted and does not break interpret endpoint."""
        fake_id = "00000000-0000-0000-0000-000000000001"
        headers = {**de_auth_headers, "Accept-Language": "fr"}
        resp = await de_client.post(
            f"{MODULE_PREFIX}/pois/{fake_id}/interpret",
            headers=headers,
        )
        # 404 because POI doesn't exist, but no 422/500 from the lang dependency
        assert resp.status_code == 404

    async def test_batch_create_pois(self, de_client: AsyncClient, de_auth_headers) -> None:
        # First create a rule so we have a valid rule_id
        rule_resp = await de_client.post(
            f"{MODULE_PREFIX}/rules",
            json={
                "name": "batch_rule",
                "conditions": [{"field": "x", "operator": ">", "value": 0}],
                "priority": "medium",
            },
            headers=de_auth_headers,
        )
        rule_id = rule_resp.json()["id"]

        resp = await de_client.post(
            f"{MODULE_PREFIX}/pois/batch",
            json={
                "pois": [
                    {
                        "source_id": "src_1",
                        "rule_id": rule_id,
                        "rule_name": "batch_rule",
                        "score": 55.0,
                        "ra": 180.0,
                        "dec": 45.0,
                        "source_data": {"phot_g_mean_mag": 12.0},
                        "anomalies": [],
                    },
                ],
            },
            headers=de_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["created"] == 1
        assert data["failed"] == 0


# -- Scan endpoint -----------------------------------------------------------


class TestScanEndpoint:
    async def test_scan_target_not_found(self, de_client: AsyncClient, de_auth_headers) -> None:
        with patch(
            "backend.modules.discovery_engine.factory.VizierSource",
        ) as MockVizier:
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(return_value=None)
            MockVizier.return_value = instance

            resp = await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "NonExistentObject123"},
                headers=de_auth_headers,
            )
            assert resp.status_code == 404

    async def test_scan_simbad_unexpected_error_returns_503(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        """#231: unexpected exception during name resolution -> 503, not 500."""
        with patch(
            "backend.modules.discovery_engine.factory.VizierSource",
        ) as MockVizier:
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(
                side_effect=RuntimeError("unexpected astroquery failure")
            )
            MockVizier.return_value = instance

            resp = await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "M31"},
                headers=de_auth_headers,
            )
            assert resp.status_code == 503

    async def test_scan_empty_region(self, de_client: AsyncClient, de_auth_headers) -> None:
        with patch(
            "backend.modules.discovery_engine.factory.VizierSource",
        ) as MockVizier:
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(return_value={"ra": 10.0, "dec": 41.0})
            import pandas as pd

            instance.query_catalog = AsyncMock(return_value=pd.DataFrame())
            MockVizier.return_value = instance

            resp = await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "M31"},
                headers=de_auth_headers,
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["success"] is True
            assert data["sources_scanned"] == 0

    async def test_anomaly_detection_failure_degrades_gracefully(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        """Anomaly detection failure degrades gracefully -- scan continues without anomalies."""
        import pandas as pd

        with (
            patch("backend.modules.discovery_engine.factory.VizierSource") as MockVizier,
            patch(
                "backend.modules.discovery_engine.service.AnomalyService.analyze_crossmatch_data",
                side_effect=ValueError("malformed data"),
            ),
        ):
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(return_value={"ra": 83.8, "dec": -5.4})
            instance.query_catalog = AsyncMock(
                return_value=pd.DataFrame([{"source_id": "1", "ra": 83.8, "dec": -5.4}])
            )
            MockVizier.return_value = instance

            resp = await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "Orion"},
                headers=de_auth_headers,
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["success"] is True
            assert body["sources_scanned"] == 1

    async def test_regression_issue25_a_ensure_rule_failure_degrades_gracefully(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        """ISSUE-25-A: _ensure_rule_in_db failure skips the POI gracefully (no hard 500)."""
        import pandas as pd

        with (
            patch("backend.modules.discovery_engine.factory.VizierSource") as MockVizier,
            patch(
                "backend.modules.discovery_engine.service.DiscoveryService._ensure_rule_in_db",
                side_effect=RuntimeError("db connection lost"),
            ),
            patch(
                "backend.modules.discovery_engine.service.AnomalyService.analyze_crossmatch_data",
                return_value={
                    "source_anomalies": {},
                    "total_anomalies": 0,
                },
            ),
            patch(
                "backend.modules.discovery_engine.rules_service.RulesService.evaluate_dataframe",
                return_value=[
                    type(
                        "POIResult",
                        (),
                        {
                            "rule_id": "preset_wd",
                            "rule_name": "White Dwarf Hunt",
                            "source_id": "src_1",
                            "score": 60.0,
                            "ra": 83.8,
                            "dec": -5.4,
                            "source_data": {},
                            "anomalies": [],
                        },
                    )()
                ],
            ),
        ):
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(return_value={"ra": 83.8, "dec": -5.4})
            instance.query_catalog = AsyncMock(
                return_value=pd.DataFrame([{"source_id": "src_1", "ra": 83.8, "dec": -5.4}])
            )
            MockVizier.return_value = instance

            resp = await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "Orion"},
                headers=de_auth_headers,
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["success"] is True
            assert data["pois_found"] == 0


# -- Stats endpoint ----------------------------------------------------------


class TestStatsEndpoint:
    async def test_stats_empty(self, de_client: AsyncClient, de_auth_headers) -> None:
        resp = await de_client.get(f"{MODULE_PREFIX}/stats", headers=de_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["avg_score"] == 0.0
        assert "rules" in data


# -- Regression: ISSUE-19-B --------------------------------------------------


class TestRegressionIssue19B:
    """_ensure_rule_in_db must recover from IntegrityError (race condition)."""

    async def test_regression_issue19b_ensure_rule_integrity_error_recovers(self):
        """When save_rule raises IntegrityError (concurrent insert), _ensure_rule_in_db
        must rollback and re-select the existing row instead of propagating the error."""
        from backend.modules.discovery_engine.models import DiscoveryRule as RuleModel
        from backend.modules.discovery_engine.rules_service import get_preset_rules
        from backend.modules.discovery_engine.service import DiscoveryService

        preset = get_preset_rules()[0]
        existing_rule = MagicMock(spec=RuleModel)
        existing_rule.id = uuid.uuid4()
        existing_rule.name = preset.name

        # First SELECT returns None (race: not yet inserted at check time),
        # then after rollback the re-SELECT returns the existing rule.
        execute_results = [
            MagicMock(**{"scalar_one_or_none.return_value": None}),
            MagicMock(**{"scalar_one_or_none.return_value": existing_rule}),
        ]

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=execute_results)
        mock_session.rollback = AsyncMock()

        svc = DiscoveryService(db=mock_session, cache=MagicMock(), vizier=MagicMock())
        svc._rule_repo.save_rule = AsyncMock(
            side_effect=IntegrityError("INSERT", {}, Exception("duplicate key"))
        )

        result = await svc._ensure_rule_in_db(preset.id, preset.name, uuid.uuid4())

        assert result is existing_rule
        mock_session.rollback.assert_awaited_once()
        assert mock_session.execute.await_count == 2


# -- Regression: F-178 (preset toggle bypass) --------------------------------


class TestRegressionF178PresetToggle:
    """F-178: non-admin users must not toggle preset rules (user_id=None)."""

    async def _create_preset_rule(self, de_client, de_admin_headers):
        """Create a preset rule via scan (presets are user_id=None, is_preset=True)."""
        import pandas as pd

        with (
            patch("backend.modules.discovery_engine.factory.VizierSource") as MockVizier,
            patch(
                "backend.modules.discovery_engine.service.AnomalyService.analyze_crossmatch_data",
                return_value={"source_anomalies": {}, "total_anomalies": 0},
            ),
            patch(
                "backend.modules.discovery_engine.rules_service.RulesService.evaluate_dataframe",
                return_value=[
                    type(
                        "POIResult",
                        (),
                        {
                            "rule_id": "preset_wd",
                            "rule_name": "White Dwarf Hunt",
                            "source_id": "src_1",
                            "score": 60.0,
                            "ra": 83.8,
                            "dec": -5.4,
                            "source_data": {},
                            "anomalies": [],
                        },
                    )()
                ],
            ),
        ):
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(return_value={"ra": 83.8, "dec": -5.4})
            instance.query_catalog = AsyncMock(
                return_value=pd.DataFrame([{"source_id": "src_1", "ra": 83.8, "dec": -5.4}])
            )
            MockVizier.return_value = instance

            await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "Orion"},
                headers=de_admin_headers,
            )

        # Fetch the preset rule from the rules list
        resp = await de_client.get(f"{MODULE_PREFIX}/rules", headers=de_admin_headers)
        rules = resp.json()
        preset_rules = [r for r in rules if r["is_preset"]]
        assert len(preset_rules) > 0, "No preset rule was created by scan"
        return preset_rules[0]

    async def test_regression_f178_toggle_preset_hidden_for_non_admin(
        self, de_client: AsyncClient, de_auth_headers, de_admin_headers
    ) -> None:
        """Non-admin user must get 404 when toggling a preset rule (ownership check hides existence)."""
        preset = await self._create_preset_rule(de_client, de_admin_headers)
        resp = await de_client.post(
            f"{MODULE_PREFIX}/rules/{preset['id']}/toggle",
            headers=de_auth_headers,
        )
        assert resp.status_code == 404

    async def test_regression_f178_toggle_preset_forbidden_for_admin(
        self, de_client: AsyncClient, de_admin_headers
    ) -> None:
        """Admin user must NOT be able to toggle a preset rule (consistent with PUT/DELETE)."""
        preset = await self._create_preset_rule(de_client, de_admin_headers)
        resp = await de_client.post(
            f"{MODULE_PREFIX}/rules/{preset['id']}/toggle",
            headers=de_admin_headers,
        )
        assert resp.status_code == 403


# -- Regression: F-179 (LLM exception info leak) ----------------------------


class TestRegressionF179InterpretLeak:
    """F-179: interpret_poi must not leak internal exception details."""

    async def test_regression_f179_interpret_error_returns_generic_message(
        self, de_app: FastAPI, de_client: AsyncClient, de_auth_headers, test_user
    ) -> None:
        """When LLM raises an exception, the response must not contain internal details."""
        from backend.core.deps import get_current_user

        fake_poi_id = uuid.uuid4()

        mock_poi = MagicMock()
        mock_poi.user_id = test_user.id

        de_app.dependency_overrides[get_current_user] = lambda: test_user

        try:
            with (
                patch(
                    "backend.modules.discovery_engine.poi_repository.POIRepository.get_poi",
                    new_callable=AsyncMock,
                    return_value=mock_poi,
                ),
                patch(
                    "backend.shared.llm.client.create_llm_client",
                    side_effect=ConnectionError(
                        "Connection refused to http://internal-llm:8080/v1"
                    ),
                ),
            ):
                resp = await de_client.post(
                    f"{MODULE_PREFIX}/pois/{fake_poi_id}/interpret",
                    headers=de_auth_headers,
                )
                assert resp.status_code == 503
                data = resp.json()
                assert "internal-llm" not in data.get("detail", "")
                assert "8080" not in data.get("detail", "")
        finally:
            de_app.dependency_overrides.pop(get_current_user, None)


# -- Regression: F-180 (scan_region error info leak) -------------------------


class TestRegressionF180ScanLeak:
    """F-180: scan_region must not leak internal error details in 422 responses."""

    async def test_regression_f180_scan_anomaly_error_no_leak(
        self, de_client: AsyncClient, de_auth_headers
    ) -> None:
        """When analyze_crossmatch_data raises, scan degrades -- no internal detail leaked."""
        import pandas as pd

        with (
            patch("backend.modules.discovery_engine.factory.VizierSource") as MockVizier,
            patch(
                "backend.modules.discovery_engine.service.AnomalyService.analyze_crossmatch_data",
                side_effect=ValueError("column 'internal_flux_ratio' is required"),
            ),
        ):
            instance = AsyncMock()
            instance.resolve_object_name = AsyncMock(return_value={"ra": 83.8, "dec": -5.4})
            instance.query_catalog = AsyncMock(
                return_value=pd.DataFrame([{"source_id": "1", "ra": 83.8, "dec": -5.4}])
            )
            MockVizier.return_value = instance

            resp = await de_client.post(
                f"{MODULE_PREFIX}/scan",
                json={"target": "Orion"},
                headers=de_auth_headers,
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["success"] is True
            assert "internal_flux_ratio" not in str(body)


# -- Regression: F-310 (LLM init failure silent) ----------------------------


class TestRegressionF310LLMInitLogging:
    """F-310: LLM client factory must log failure at debug level."""

    def test_regression_F310_discovery_llm_init_failure_logged(self) -> None:
        from backend.modules.discovery_engine.factory import build_discovery_service

        mock_db = MagicMock()
        mock_cache = MagicMock()

        with (
            patch(
                "backend.shared.llm.client.create_llm_client",
                side_effect=RuntimeError("bad config"),
            ),
            patch("backend.core.config.get_settings"),
            patch("backend.modules.discovery_engine.factory.VizierSource"),
            patch("backend.modules.discovery_engine.factory.logger") as mock_logger,
        ):
            build_discovery_service(db=mock_db, cache=mock_cache)
            mock_logger.warning.assert_called_once()
            assert "bad config" in str(mock_logger.warning.call_args)

"""Tests for DiscoveryService -- persistence and caching logic."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.modules.discovery_engine.service import DiscoveryService


def _make_poi_result(source_id: str, rule_id: str, rule_name: str):
    """Create a fake POI result for testing."""
    return SimpleNamespace(
        source_id=source_id,
        rule_id=rule_id,
        rule_name=rule_name,
        score=0.8,
        ra=180.0,
        dec=45.0,
        source_data={"mag": 15.0},
        anomalies=[],
    )


class TestPersistPoisCaching:
    """F-270: _persist_pois must cache rule lookups to avoid N+1 queries."""

    @pytest.mark.asyncio
    async def test_regression_F270_same_rule_queried_once(self):
        """5 POIs with the same rule_name -> _ensure_rule_in_db called once, not 5."""
        db = AsyncMock()
        cache = MagicMock()
        vizier = MagicMock()
        svc = DiscoveryService(db=db, cache=cache, vizier=vizier)

        fake_rule = MagicMock(id="rule-uuid-1")
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        svc._poi_svc = MagicMock()
        svc._poi_svc.create_poi = AsyncMock(return_value={"id": "poi-1"})

        pois = [_make_poi_result(f"src-{i}", "rule-a", "high_pm_star") for i in range(5)]

        import uuid

        await svc._persist_pois(pois, uuid.uuid4(), "test-region")

        assert svc._ensure_rule_in_db.await_count == 1

    @pytest.mark.asyncio
    async def test_regression_F270_distinct_rules_each_queried_once(self):
        """10 POIs across 3 rules -> _ensure_rule_in_db called 3 times, not 10."""
        db = AsyncMock()
        cache = MagicMock()
        vizier = MagicMock()
        svc = DiscoveryService(db=db, cache=cache, vizier=vizier)

        rules = {
            "rule_a": MagicMock(id="r1"),
            "rule_b": MagicMock(id="r2"),
            "rule_c": MagicMock(id="r3"),
        }
        svc._ensure_rule_in_db = AsyncMock(side_effect=lambda _pid, name, _uid: rules[name])
        svc._poi_svc = MagicMock()
        svc._poi_svc.create_poi = AsyncMock(return_value={"id": "poi-1"})

        rule_names = ["rule_a"] * 4 + ["rule_b"] * 3 + ["rule_c"] * 3
        pois = [_make_poi_result(f"src-{i}", f"id-{n}", n) for i, n in enumerate(rule_names)]

        import uuid

        await svc._persist_pois(pois, uuid.uuid4(), "test-region")

        assert svc._ensure_rule_in_db.await_count == 3

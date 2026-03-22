"""Tests for DiscoveryService -- persistence and caching logic."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.core.exceptions import NotFoundError, ServiceUnavailableError
from backend.modules.discovery_engine.schemas import BatchPOIItem
from backend.modules.discovery_engine.service import DiscoveryService
from backend.shared.data_sources.vizier import SimbadError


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


def _make_batch_item(**overrides) -> BatchPOIItem:
    """Create a BatchPOIItem with sensible defaults."""
    defaults = {
        "source_id": "Gaia DR3 999",
        "ra": 180.0,
        "dec": 45.0,
        "rule_id": "high_pm",
        "rule_name": "High Proper Motion",
        "score": 75.0,
        "source_data": {"mag": 14.5},
        "anomalies": [],
    }
    defaults.update(overrides)
    return BatchPOIItem(**defaults)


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
        assert svc._poi_svc.create_poi.await_count == 5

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
        assert svc._poi_svc.create_poi.await_count == 10


# -- Batch create POIs (F-327) -----------------------------------------------


def _build_svc() -> tuple[DiscoveryService, AsyncMock, MagicMock, MagicMock]:
    """Build a DiscoveryService with mocked dependencies, return (svc, db, poi_svc, rule_repo)."""
    db = AsyncMock()
    cache = MagicMock()
    vizier = MagicMock()
    svc = DiscoveryService(db=db, cache=cache, vizier=vizier)
    poi_svc = MagicMock()
    poi_svc.create_poi = AsyncMock(return_value=MagicMock(id=uuid.uuid4()))
    svc._poi_svc = poi_svc
    rule_repo = MagicMock()
    rule_repo.get_rule = AsyncMock(return_value=None)
    svc._rule_repo = rule_repo
    return svc, db, poi_svc, rule_repo


class TestBatchCreatePois:
    """F-327: DiscoveryService.batch_create_pois business logic."""

    @pytest.mark.asyncio
    async def test_batch_create_with_valid_uuid_rule_id(self):
        """UUID-format rule_id -> lookup via get_rule, ownership OK."""
        svc, _db, _poi_svc, rule_repo = _build_svc()
        rule_uuid = uuid.uuid4()
        user_id = uuid.uuid4()
        owned_rule = MagicMock(user_id=user_id)
        rule_repo.get_rule = AsyncMock(return_value=owned_rule)

        item = _make_batch_item(rule_id=str(rule_uuid))
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 1
        assert result["failed"] == 0
        rule_repo.get_rule.assert_awaited_once_with(rule_uuid)
        _poi_svc.create_poi.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_batch_create_with_short_rule_id(self):
        """Short rule_id (preset string) -> _ensure_rule_in_db path."""
        svc, _db, _poi_svc, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)

        item = _make_batch_item(rule_id="high_pm", rule_name="High PM")
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 1
        assert result["failed"] == 0
        svc._ensure_rule_in_db.assert_awaited_once_with("high_pm", "High PM", user_id)

    @pytest.mark.asyncio
    async def test_batch_create_invalid_uuid_fallback(self):
        """Long string that is NOT a valid UUID -> fallback to _ensure_rule_in_db."""
        svc, _db, _poi_svc, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)

        item = _make_batch_item(rule_id="not-a-valid-uuid-string")
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 1
        assert result["failed"] == 0
        svc._ensure_rule_in_db.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_batch_create_forbidden_rule(self):
        """Rule owned by another user -> item skipped, not propagated."""
        svc, _db, _poi_svc, rule_repo = _build_svc()
        user_id = uuid.uuid4()
        other_user = uuid.uuid4()
        rule_uuid = uuid.uuid4()
        foreign_rule = MagicMock(user_id=other_user)
        rule_repo.get_rule = AsyncMock(return_value=foreign_rule)

        item = _make_batch_item(rule_id=str(rule_uuid))
        result = await svc.batch_create_pois(items=[item], user_id=user_id)
        assert result["created"] == 0
        assert result["failed"] == 1
        assert any("Not allowed" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_batch_create_failure_rollback(self):
        """Exception in create_poi -> rollback + continue."""
        svc, db, poi_svc, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        poi_svc.create_poi = AsyncMock(side_effect=RuntimeError("db boom"))

        item = _make_batch_item()
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 0
        assert result["failed"] == 1
        db.rollback.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_batch_create_partial_success(self):
        """3 items, 1 fails -> created=2, failed=1."""
        svc, _db, poi_svc, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)

        call_count = 0

        async def _create_poi_side_effect(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise RuntimeError("boom")
            return MagicMock(id=uuid.uuid4())

        poi_svc.create_poi = AsyncMock(side_effect=_create_poi_side_effect)

        items = [_make_batch_item(source_id=f"src-{i}") for i in range(3)]
        result = await svc.batch_create_pois(items=items, user_id=user_id)

        assert result["created"] == 2
        assert result["failed"] == 1
        assert poi_svc.create_poi.await_count == 3

    @pytest.mark.asyncio
    async def test_batch_create_uuid_rule_not_found_returns_explicit_error(self):
        """L-001: Valid UUID rule_id that does not exist in DB -> failed + explicit error message."""
        svc, _db, poi_svc, rule_repo = _build_svc()
        user_id = uuid.uuid4()
        missing_rule_uuid = uuid.uuid4()
        # get_rule returns None (rule does not exist)
        rule_repo.get_rule = AsyncMock(return_value=None)

        item = _make_batch_item(rule_id=str(missing_rule_uuid), source_id="Gaia DR3 42")
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 0
        assert result["failed"] == 1
        assert len(result["errors"]) == 1
        assert str(missing_rule_uuid) in result["errors"][0]
        assert "Gaia DR3 42" in result["errors"][0]
        # create_poi must NOT be called when rule doesn't exist
        poi_svc.create_poi.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_batch_create_errors_returned_on_create_failure(self):
        """Errors list includes message when create_poi raises."""
        svc, _db, poi_svc, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        poi_svc.create_poi = AsyncMock(side_effect=RuntimeError("db boom"))

        item = _make_batch_item(source_id="src-err")
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["failed"] == 1
        assert len(result["errors"]) == 1
        assert "src-err" in result["errors"][0]


# -- Resolve coordinates (F-231) ----------------------------------------------


class TestResolveCoordinates:
    """#231: SimbadError in _resolve_coordinates must return 503, not 500."""

    @pytest.mark.asyncio
    async def test_resolve_simbad_error_returns_503(self):
        """SimbadError from resolve_object_name -> ServiceUnavailableError."""
        svc, _, _, _ = _build_svc()
        svc._vizier.resolve_object_name = AsyncMock(side_effect=SimbadError("connection refused"))

        with pytest.raises(ServiceUnavailableError, match="SIMBAD service unavailable"):
            await svc._resolve_coordinates(ra=None, dec=None, target="M31")

    @pytest.mark.asyncio
    async def test_resolve_object_not_found_returns_404(self):
        """resolve_object_name returns None -> NotFoundError (non-regression)."""
        svc, _, _, _ = _build_svc()
        svc._vizier.resolve_object_name = AsyncMock(return_value=None)

        with pytest.raises(NotFoundError, match="Object 'FakeObject' not found"):
            await svc._resolve_coordinates(ra=None, dec=None, target="FakeObject")

    @pytest.mark.asyncio
    async def test_resolve_unexpected_error_returns_503(self):
        """#231: non-SimbadError from resolve_object_name -> ServiceUnavailableError, not 500."""
        svc, _, _, _ = _build_svc()
        svc._vizier.resolve_object_name = AsyncMock(
            side_effect=RuntimeError("unexpected astroquery failure")
        )

        with pytest.raises(
            ServiceUnavailableError, match="Name resolution temporarily unavailable"
        ):
            await svc._resolve_coordinates(ra=None, dec=None, target="M31")

    @pytest.mark.asyncio
    async def test_resolve_with_explicit_coords_skips_simbad(self):
        """When ra/dec are provided, SIMBAD is not called even if target is given."""
        svc, _, _, _ = _build_svc()
        svc._vizier.resolve_object_name = AsyncMock()

        ra, dec = await svc._resolve_coordinates(ra=10.68, dec=41.27, target="M31")

        assert ra == 10.68
        assert dec == 41.27
        svc._vizier.resolve_object_name.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_resolve_successful_name_resolution(self):
        """Target name is resolved to coordinates via SIMBAD."""
        svc, _, _, _ = _build_svc()
        svc._vizier.resolve_object_name = AsyncMock(
            return_value={"ra": 10.68, "dec": 41.27, "name": "M31"}
        )

        ra, dec = await svc._resolve_coordinates(ra=None, dec=None, target="M31")

        assert ra == 10.68
        assert dec == 41.27
        svc._vizier.resolve_object_name.assert_awaited_once_with("M31")

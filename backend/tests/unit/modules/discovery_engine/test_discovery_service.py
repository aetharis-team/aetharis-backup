"""Tests for DiscoveryService -- persistence and caching logic."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.core.exceptions import NotFoundError, ServiceUnavailableError
from backend.modules.discovery_engine.matcher_integration import ExternalMatchResult
from backend.modules.discovery_engine.schemas import BatchPOIItem
from backend.modules.discovery_engine.service import DiscoveryService
from backend.shared.data_sources.vizier import SimbadError

pytestmark = pytest.mark.unit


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
    return BatchPOIItem.model_validate(defaults)


def _setup_persist_mocks(svc: DiscoveryService) -> None:
    """Configure poi_repo mocks for bulk persist tests."""
    svc._poi_repo = MagicMock()
    svc._poi_repo.filter_existing_source_ids = AsyncMock(return_value=set())
    svc._poi_repo.bulk_create_pois = AsyncMock(side_effect=lambda pois: pois)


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
        _setup_persist_mocks(svc)

        pois = [_make_poi_result(f"src-{i}", "rule-a", "high_pm_star") for i in range(5)]

        await svc._persist_pois(pois, uuid.uuid4(), "test-region")

        assert svc._ensure_rule_in_db.await_count == 1
        svc._poi_repo.bulk_create_pois.assert_awaited_once()
        assert len(svc._poi_repo.bulk_create_pois.await_args[0][0]) == 5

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
        _setup_persist_mocks(svc)

        rule_names = ["rule_a"] * 4 + ["rule_b"] * 3 + ["rule_c"] * 3
        pois = [_make_poi_result(f"src-{i}", f"id-{n}", n) for i, n in enumerate(rule_names)]

        await svc._persist_pois(pois, uuid.uuid4(), "test-region")

        assert svc._ensure_rule_in_db.await_count == 3
        svc._poi_repo.bulk_create_pois.assert_awaited_once()
        assert len(svc._poi_repo.bulk_create_pois.await_args[0][0]) == 10

    @pytest.mark.asyncio
    async def test_persist_pois_skips_existing_source_ids(self):
        """Pre-filter removes duplicates: existing source_ids are not re-inserted."""
        db = AsyncMock()
        svc = DiscoveryService(db=db, cache=MagicMock(), vizier=MagicMock())
        fake_rule = MagicMock(id="rule-uuid-1")
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        _setup_persist_mocks(svc)
        svc._poi_repo.filter_existing_source_ids = AsyncMock(return_value={"src-1", "src-3"})

        pois = [_make_poi_result(f"src-{i}", "rule-a", "high_pm") for i in range(5)]
        result = await svc._persist_pois(pois, uuid.uuid4(), "test-region")

        assert len(result) == 3
        svc._poi_repo.bulk_create_pois.assert_awaited_once()
        assert len(svc._poi_repo.bulk_create_pois.await_args[0][0]) == 3

    @pytest.mark.asyncio
    async def test_persist_pois_bulk_failure_returns_empty(self):
        """If bulk_create_pois raises, _persist_pois returns [] (graceful degradation)."""
        db = AsyncMock()
        svc = DiscoveryService(db=db, cache=MagicMock(), vizier=MagicMock())
        fake_rule = MagicMock(id="rule-uuid-1")
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        _setup_persist_mocks(svc)
        svc._poi_repo.bulk_create_pois = AsyncMock(side_effect=RuntimeError("db boom"))

        pois = [_make_poi_result("src-1", "rule-a", "high_pm")]
        result = await svc._persist_pois(pois, uuid.uuid4(), "test-region")

        assert result == []
        db.rollback.assert_awaited_once()


# -- Batch create POIs (F-327) -----------------------------------------------


def _build_svc() -> tuple[DiscoveryService, AsyncMock, MagicMock, MagicMock]:
    """Build a DiscoveryService with mocked dependencies, return (svc, db, poi_repo, rule_repo)."""
    db = AsyncMock()
    cache = MagicMock()
    vizier = MagicMock()
    svc = DiscoveryService(db=db, cache=cache, vizier=vizier)
    poi_repo = MagicMock()
    poi_repo.filter_existing_source_ids = AsyncMock(return_value=set())
    poi_repo.bulk_create_pois = AsyncMock(side_effect=lambda pois: pois)
    svc._poi_repo = poi_repo
    rule_repo = MagicMock()
    rule_repo.get_rule = AsyncMock(return_value=None)
    svc._rule_repo = rule_repo
    return svc, db, poi_repo, rule_repo


class TestBatchCreatePois:
    """F-327: DiscoveryService.batch_create_pois business logic."""

    @pytest.mark.asyncio
    async def test_batch_create_with_valid_uuid_rule_id(self):
        """UUID-format rule_id -> lookup via get_rule, ownership OK."""
        svc, _db, poi_repo, rule_repo = _build_svc()
        rule_uuid = uuid.uuid4()
        user_id = uuid.uuid4()
        owned_rule = MagicMock(user_id=user_id)
        rule_repo.get_rule = AsyncMock(return_value=owned_rule)

        item = _make_batch_item(rule_id=str(rule_uuid))
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 1
        assert result["failed"] == 0
        rule_repo.get_rule.assert_awaited_once_with(rule_uuid)
        poi_repo.bulk_create_pois.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_batch_create_with_short_rule_id(self):
        """Short rule_id (preset string) -> _ensure_rule_in_db path."""
        svc, _db, _poi_repo, _rule_repo = _build_svc()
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
        svc, _db, _poi_repo, _rule_repo = _build_svc()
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
        svc, _db, _poi_repo, rule_repo = _build_svc()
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
    async def test_batch_create_bulk_failure_rollback(self):
        """Exception in bulk_create_pois -> rollback + failure reported."""
        svc, db, poi_repo, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        poi_repo.bulk_create_pois = AsyncMock(side_effect=RuntimeError("db boom"))

        item = _make_batch_item()
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 0
        assert result["failed"] == 1
        assert result["success"] is False
        db.rollback.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_batch_create_partial_success_via_rule_validation(self):
        """3 items: 1 fails rule validation, 2 succeed in bulk insert."""
        svc, _db, poi_repo, rule_repo = _build_svc()
        user_id = uuid.uuid4()

        valid_rule = MagicMock(user_id=user_id)
        other_user = uuid.uuid4()
        foreign_rule = MagicMock(user_id=other_user)

        valid_uuid = uuid.uuid4()
        forbidden_uuid = uuid.uuid4()

        async def _get_rule_side_effect(rule_id):
            if rule_id == forbidden_uuid:
                return foreign_rule
            return valid_rule

        rule_repo.get_rule = AsyncMock(side_effect=_get_rule_side_effect)

        items = [
            _make_batch_item(source_id="src-0", rule_id=str(valid_uuid)),
            _make_batch_item(source_id="src-1", rule_id=str(forbidden_uuid)),
            _make_batch_item(source_id="src-2", rule_id=str(valid_uuid)),
        ]
        result = await svc.batch_create_pois(items=items, user_id=user_id)

        assert result["created"] == 2
        assert result["failed"] == 1
        poi_repo.bulk_create_pois.assert_awaited_once()
        assert len(poi_repo.bulk_create_pois.await_args[0][0]) == 2

    @pytest.mark.asyncio
    async def test_batch_create_uuid_rule_not_found_returns_explicit_error(self):
        """L-001: Valid UUID rule_id that does not exist in DB -> failed + explicit error message."""
        svc, _db, poi_repo, rule_repo = _build_svc()
        user_id = uuid.uuid4()
        missing_rule_uuid = uuid.uuid4()
        rule_repo.get_rule = AsyncMock(return_value=None)

        item = _make_batch_item(rule_id=str(missing_rule_uuid), source_id="Gaia DR3 42")
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["created"] == 0
        assert result["failed"] == 1
        assert len(result["errors"]) == 1
        assert str(missing_rule_uuid) in result["errors"][0]
        assert "Gaia DR3 42" in result["errors"][0]
        poi_repo.bulk_create_pois.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_batch_create_errors_returned_on_bulk_failure(self):
        """Errors list includes message when bulk_create_pois raises."""
        svc, _db, poi_repo, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        poi_repo.bulk_create_pois = AsyncMock(side_effect=RuntimeError("db boom"))

        item = _make_batch_item(source_id="src-err")
        result = await svc.batch_create_pois(items=[item], user_id=user_id)

        assert result["failed"] == 1
        assert len(result["errors"]) == 1
        assert "Bulk insert failed" in result["errors"][0]

    @pytest.mark.asyncio
    async def test_batch_create_rule_cache_prevents_n_plus_1(self):
        """5 items with same preset rule -> _ensure_rule_in_db called once, not 5."""
        svc, _db, _poi_repo, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)

        items = [
            _make_batch_item(source_id=f"src-{i}", rule_id="high_pm", rule_name="High PM")
            for i in range(5)
        ]
        result = await svc.batch_create_pois(items=items, user_id=user_id)

        assert result["created"] == 5
        svc._ensure_rule_in_db.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_batch_create_skips_existing_source_ids(self):
        """Pre-filter removes duplicates: existing source_ids are skipped."""
        svc, _db, poi_repo, _rule_repo = _build_svc()
        user_id = uuid.uuid4()
        fake_rule = MagicMock(id=uuid.uuid4())
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)
        poi_repo.filter_existing_source_ids = AsyncMock(return_value={"src-1"})

        items = [_make_batch_item(source_id=f"src-{i}") for i in range(3)]
        result = await svc.batch_create_pois(items=items, user_id=user_id)

        assert result["created"] == 2
        assert result["failed"] == 1
        poi_repo.bulk_create_pois.assert_awaited_once()
        assert len(poi_repo.bulk_create_pois.await_args[0][0]) == 2


# -- Resolve coordinates (F-231) ----------------------------------------------


class TestResolveCoordinates:
    """#231: SimbadError in _resolve_coordinates must return 503, not 500."""

    @pytest.mark.asyncio
    async def test_resolve_simbad_error_returns_503(self):
        """SimbadError from resolve_object_name -> ServiceUnavailableError."""
        svc, _, _, _ = _build_svc()
        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock(side_effect=SimbadError("connection refused"))

        with pytest.raises(ServiceUnavailableError, match="SIMBAD service unavailable"):
            await svc._resolve_coordinates(ra=None, dec=None, target="M31")

    @pytest.mark.asyncio
    async def test_resolve_object_not_found_returns_404(self):
        """resolve_object_name returns None -> NotFoundError (non-regression)."""
        svc, _, _, _ = _build_svc()
        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock(return_value=None)

        with pytest.raises(NotFoundError, match="Object 'FakeObject' not found"):
            await svc._resolve_coordinates(ra=None, dec=None, target="FakeObject")

    @pytest.mark.asyncio
    async def test_resolve_unexpected_error_returns_503(self):
        """#231: non-SimbadError from resolve_object_name -> ServiceUnavailableError, not 500."""
        svc, _, _, _ = _build_svc()
        assert svc._vizier is not None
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
        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock()

        ra, dec = await svc._resolve_coordinates(ra=10.68, dec=41.27, target="M31")

        assert ra == 10.68
        assert dec == 41.27
        assert svc._vizier is not None
        svc._vizier.resolve_object_name.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_resolve_successful_name_resolution(self):
        """Target name is resolved to coordinates via SIMBAD."""
        svc, _, _, _ = _build_svc()
        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock(
            return_value={"ra": 10.68, "dec": 41.27, "name": "M31"}
        )

        ra, dec = await svc._resolve_coordinates(ra=None, dec=None, target="M31")

        assert ra == 10.68
        assert dec == 41.27
        assert svc._vizier is not None
        svc._vizier.resolve_object_name.assert_awaited_once_with("M31")


# -- External matching wiring (F-405) ----------------------------------------


def _make_external_match(
    external_id: str = "simbad:HD 123",
    source: str = "simbad",
    name: str = "HD 123",
    ra: float = 180.0,
    dec: float = 45.0,
    sep: float = 1.5,
    conf: float = 0.95,
) -> ExternalMatchResult:
    return ExternalMatchResult(
        external_id=external_id,
        source=source,
        name=name,
        object_type="Star",
        ra=ra,
        dec=dec,
        magnitude=8.5,
        separation_arcsec=sep,
        confidence=conf,
    )


def _build_svc_with_matcher() -> tuple[
    DiscoveryService, AsyncMock, MagicMock, MagicMock, AsyncMock
]:
    """Build a DiscoveryService with mocked matcher. Returns (svc, db, poi_repo, rule_repo, matcher)."""
    db = AsyncMock()
    cache = MagicMock()
    vizier = MagicMock()
    matcher = AsyncMock()
    svc = DiscoveryService(db=db, cache=cache, vizier=vizier, matcher=matcher)
    poi_repo = MagicMock()
    poi_repo.filter_existing_source_ids = AsyncMock(return_value=set())
    poi_repo.bulk_create_pois = AsyncMock(side_effect=lambda pois: pois)
    svc._poi_repo = poi_repo
    ext_poi_repo = MagicMock()
    ext_poi_repo.get_or_create_external_poi = AsyncMock(
        return_value=(MagicMock(id=uuid.uuid4()), True)
    )
    ext_poi_repo.link_match = AsyncMock(return_value=MagicMock())
    svc._ext_poi_repo = ext_poi_repo
    rule_repo = MagicMock()
    svc._rule_repo = rule_repo
    return svc, db, poi_repo, rule_repo, matcher


class TestExternalMatchingWiring:
    """F-405: DiscoveryMatcher wired into scan pipeline."""

    @pytest.mark.asyncio
    async def test_scan_with_match_external_true_calls_matcher(self):
        """When match_external=True, match_pois_batch is called after persist."""
        svc, _, _poi_repo, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        created_pois = [fake_poi]

        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [_make_external_match()]})

        await svc._run_external_matching(created_pois, user_id)

        matcher.match_pois_batch.assert_awaited_once_with(created_pois)
        svc._ext_poi_repo.get_or_create_external_poi.assert_awaited_once()
        svc._ext_poi_repo.link_match.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_scan_with_match_external_false_skips_matcher(self):
        """When match_external=False (default), matcher is never called."""
        svc, _, _poi_repo, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        fake_rule = MagicMock(id="rule-uuid-1")
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)

        import pandas as pd

        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock(return_value={"ra": 180.0, "dec": 45.0})
        assert svc._vizier is not None
        svc._vizier.query_catalog = AsyncMock(
            return_value=pd.DataFrame([{"source_id": "s1", "ra": 180.0, "dec": 45.0}])
        )

        with (
            patch("backend.modules.discovery_engine.service.FormulaProvider") as MockProvider,
            patch("backend.modules.discovery_engine.service.AnomalyService"),
            patch("backend.modules.discovery_engine.service.RulesService") as MockRules,
        ):
            mock_provider = AsyncMock()
            MockProvider.return_value = mock_provider
            MockRules.return_value.evaluate_dataframe.return_value = []

            result = await svc.scan_region(
                ra=180.0,
                dec=45.0,
                radius_deg=0.1,
                target=None,
                user_id=user_id,
                match_external=False,
            )

        matcher.match_pois_batch.assert_not_awaited()
        assert result["pois_found"] == 0

    @pytest.mark.asyncio
    async def test_scan_match_external_true_without_matcher_is_noop(self):
        """When match_external=True but no matcher injected, nothing happens."""
        svc, _, _, _, _ = _build_svc_with_matcher()
        # Replace matcher with None
        svc._matcher = None
        user_id = uuid.uuid4()

        fake_rule = MagicMock(id="rule-uuid-1")
        svc._ensure_rule_in_db = AsyncMock(return_value=fake_rule)

        import pandas as pd

        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock(return_value={"ra": 180.0, "dec": 45.0})
        assert svc._vizier is not None
        svc._vizier.query_catalog = AsyncMock(
            return_value=pd.DataFrame([{"source_id": "s1", "ra": 180.0, "dec": 45.0}])
        )

        with (
            patch("backend.modules.discovery_engine.service.FormulaProvider") as MockProvider,
            patch("backend.modules.discovery_engine.service.AnomalyService"),
            patch("backend.modules.discovery_engine.service.RulesService") as MockRules,
        ):
            mock_provider = AsyncMock()
            MockProvider.return_value = mock_provider
            MockRules.return_value.evaluate_dataframe.return_value = []

            # Should not raise
            result = await svc.scan_region(
                ra=180.0,
                dec=45.0,
                radius_deg=0.1,
                target=None,
                user_id=user_id,
                match_external=True,
            )

        assert result["pois_found"] == 0

    @pytest.mark.asyncio
    async def test_matcher_failure_is_best_effort(self):
        """If matcher raises, scan continues normally without matches."""
        svc, _, _poi_repo, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        created_pois = [fake_poi]

        matcher.match_pois_batch = AsyncMock(side_effect=RuntimeError("SIMBAD connection refused"))

        # Should NOT raise
        await svc._run_external_matching(created_pois, user_id)

        matcher.match_pois_batch.assert_awaited_once()
        svc._ext_poi_repo.get_or_create_external_poi.assert_not_awaited()
        svc._ext_poi_repo.link_match.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_multiple_matches_persisted(self):
        """Multiple matches for a POI all get persisted."""
        svc, _, _poi_repo, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")

        match1 = _make_external_match(external_id="simbad:HD 123", source="simbad", name="HD 123")
        match2 = _make_external_match(
            external_id="vsx:V* AB Aur", source="vsx", name="V* AB Aur", sep=3.0, conf=0.70
        )

        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [match1, match2]})

        await svc._run_external_matching([fake_poi], user_id)

        assert svc._ext_poi_repo.get_or_create_external_poi.await_count == 2
        assert svc._ext_poi_repo.link_match.await_count == 2

    @pytest.mark.asyncio
    async def test_link_match_failure_is_best_effort(self):
        """If link_match raises, the whole matching is best-effort (no crash)."""
        svc, _, _poi_repo, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")

        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [_make_external_match()]})
        svc._ext_poi_repo.link_match = AsyncMock(side_effect=RuntimeError("DB error"))

        # Should NOT raise
        await svc._run_external_matching([fake_poi], user_id)

    @pytest.mark.asyncio
    async def test_upsert_reuses_existing_external_poi(self):
        """get_or_create_external_poi returns existing (created=False) -- link_match still called."""
        svc, _, _poi_repo, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        existing_ext_poi = MagicMock(id=uuid.uuid4())
        svc._ext_poi_repo.get_or_create_external_poi = AsyncMock(
            return_value=(existing_ext_poi, False)
        )

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [_make_external_match()]})

        await svc._run_external_matching([fake_poi], user_id)

        svc._ext_poi_repo.get_or_create_external_poi.assert_awaited_once()
        svc._ext_poi_repo.link_match.assert_awaited_once_with(
            poi_id=fake_poi.id,
            external_poi_id=existing_ext_poi.id,
            separation_arcsec=1.5,
            confidence=0.95,
        )


# -- POI CRUD delegation (F-411) ---------------------------------------------


def _build_crud_svc() -> tuple[DiscoveryService, MagicMock, MagicMock]:
    """Build a lightweight DiscoveryService (no cache/vizier) for CRUD tests.

    Returns (svc, poi_repo_mock, rule_repo_mock).
    """
    db = AsyncMock()
    svc = DiscoveryService(db=db)
    poi_repo = MagicMock()
    rule_repo = MagicMock()
    svc._poi_repo = poi_repo
    svc._rule_repo = rule_repo
    return svc, poi_repo, rule_repo


class TestPOICRUDDelegation:
    """F-411: POI CRUD methods in DiscoveryService delegate to POIRepository."""

    @pytest.mark.asyncio
    async def test_list_pois_delegates_to_repo(self):
        from datetime import UTC, datetime

        svc, poi_repo, _ = _build_crud_svc()
        now = datetime.now(UTC)
        fake_poi = MagicMock(
            id=uuid.uuid4(),
            source_id="s1",
            rule_id=uuid.uuid4(),
            rule_name="r",
            status="new",
            score=80.0,
            ra=0.0,
            dec=0.0,
            source_data={},
            anomalies=[],
            interpretation=None,
            notes=None,
            region=None,
            created_at=now,
            updated_at=now,
            external_matches=[],
        )
        poi_repo.list_pois = AsyncMock(return_value=[fake_poi])
        poi_repo.count_pois = AsyncMock(return_value=1)
        user_id = uuid.uuid4()

        result = await svc.list_pois(
            user_id,
            status="new",
            min_score=50.0,
            order_by="score",
            descending=True,
            limit=10,
            offset=0,
        )

        assert result.total == 1
        assert len(result.pois) == 1
        poi_repo.list_pois.assert_awaited_once_with(
            user_id=user_id,
            status="new",
            min_score=50.0,
            order_by="score",
            descending=True,
            limit=10,
            offset=0,
        )
        poi_repo.count_pois.assert_awaited_once_with(
            user_id=user_id,
            status="new",
            min_score=50.0,
        )

    @pytest.mark.asyncio
    async def test_get_poi_delegates_to_repo(self):
        from datetime import UTC, datetime

        svc, poi_repo, _ = _build_crud_svc()
        now = datetime.now(UTC)
        fake_poi = MagicMock(
            id=uuid.uuid4(),
            source_id="s1",
            rule_id=uuid.uuid4(),
            rule_name="r",
            status="new",
            score=80.0,
            ra=0.0,
            dec=0.0,
            source_data={},
            anomalies=[],
            interpretation=None,
            notes=None,
            region=None,
            created_at=now,
            updated_at=now,
            user_id=None,
            external_matches=[],
        )
        poi_id = uuid.uuid4()
        user_id = fake_poi.user_id = uuid.uuid4()
        poi_repo.get_poi = AsyncMock(return_value=fake_poi)

        result = await svc.get_poi(poi_id, user_id)

        assert result.source_id == "s1"
        poi_repo.get_poi.assert_awaited_once_with(poi_id)

    @pytest.mark.asyncio
    async def test_update_poi_status_checks_ownership_then_updates(self):
        svc, poi_repo, _ = _build_crud_svc()
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()
        fake_poi = MagicMock(user_id=user_id)
        poi_repo.get_poi = AsyncMock(return_value=fake_poi)
        poi_repo.update_poi_status = AsyncMock()

        await svc.update_poi_status(poi_id, user_id, "reviewed", "looks good")

        poi_repo.get_poi.assert_awaited_once_with(poi_id)
        poi_repo.update_poi_status.assert_awaited_once_with(poi_id, "reviewed", "looks good")

    @pytest.mark.asyncio
    async def test_update_poi_status_not_found_raises(self):
        svc, poi_repo, _ = _build_crud_svc()
        poi_repo.get_poi = AsyncMock(return_value=None)

        with pytest.raises(NotFoundError, match="POI not found"):
            await svc.update_poi_status(uuid.uuid4(), uuid.uuid4(), "reviewed")

    @pytest.mark.asyncio
    async def test_update_poi_status_wrong_owner_raises(self):
        svc, poi_repo, _ = _build_crud_svc()
        fake_poi = MagicMock(user_id=uuid.uuid4())
        poi_repo.get_poi = AsyncMock(return_value=fake_poi)

        with pytest.raises(NotFoundError, match="POI not found"):
            await svc.update_poi_status(uuid.uuid4(), uuid.uuid4(), "reviewed")

    @pytest.mark.asyncio
    async def test_delete_poi_checks_ownership_then_deletes(self):
        svc, poi_repo, _ = _build_crud_svc()
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()
        fake_poi = MagicMock(user_id=user_id)
        poi_repo.get_poi = AsyncMock(return_value=fake_poi)
        poi_repo.delete_poi = AsyncMock()

        await svc.delete_poi(poi_id, user_id)

        poi_repo.get_poi.assert_awaited_once_with(poi_id)
        poi_repo.delete_poi.assert_awaited_once_with(poi_id)

    @pytest.mark.asyncio
    async def test_delete_poi_not_found_raises(self):
        svc, poi_repo, _ = _build_crud_svc()
        poi_repo.get_poi = AsyncMock(return_value=None)

        with pytest.raises(NotFoundError, match="POI not found"):
            await svc.delete_poi(uuid.uuid4(), uuid.uuid4())

    @pytest.mark.asyncio
    async def test_get_stats_aggregates_both_repos(self):
        svc, poi_repo, rule_repo = _build_crud_svc()
        user_id = uuid.uuid4()
        poi_repo.get_poi_stats = AsyncMock(
            return_value={
                "total": 5,
                "by_status": {"new": 3, "reviewed": 2},
                "avg_score": 72.5,
                "high_priority": 1,
            }
        )
        rule_repo.get_rule_stats = AsyncMock(
            return_value={
                "total": 3,
                "enabled": 2,
                "preset_count": 2,
                "custom_count": 1,
            }
        )

        result = await svc.get_stats(user_id)

        assert result["total"] == 5
        assert result["avg_score"] == 72.5
        assert result["high_priority"] == 1
        assert result["rules"]["total"] == 3
        assert result["rules"]["enabled"] == 2
        poi_repo.get_poi_stats.assert_awaited_once_with(user_id)
        rule_repo.get_rule_stats.assert_awaited_once_with(user_id)

    @pytest.mark.asyncio
    async def test_lightweight_constructor_no_cache_no_vizier(self):
        """DiscoveryService(db=db) must work for CRUD -- no cache/vizier needed."""
        db = AsyncMock()
        svc = DiscoveryService(db=db)
        assert svc._cache is None
        assert svc._vizier is None
        assert svc._poi_repo is not None
        assert svc._rule_repo is not None


# -- #485: Scientific fields surfacing ----------------------------------------


class TestPOIToResponseScientificFields:
    """#485: _poi_to_response must surface magnitude, magnitude_band, etc."""

    def test_simbad_fields_surfaced(self):
        """SIMBAD match: magnitude + magnitude_band surfaced."""
        from datetime import UTC, datetime

        db = AsyncMock()
        svc = DiscoveryService(db=db)
        now = datetime.now(UTC)

        ext_poi = SimpleNamespace(
            external_id="simbad:HD 123",
            source="simbad",
            name="HD 123",
            object_type="Star",
            magnitude=8.5,
            variability_type=None,
            properties={"magnitude_band": "V"},
        )
        ext_match = SimpleNamespace(
            external_poi=ext_poi,
            separation_arcsec=1.5,
            confidence=0.95,
        )
        poi = SimpleNamespace(
            id=uuid.uuid4(),
            source_id="s1",
            rule_id=uuid.uuid4(),
            rule_name="r",
            status="new",
            score=80.0,
            ra=0.0,
            dec=0.0,
            source_data={},
            anomalies=[],
            interpretation=None,
            notes=None,
            region=None,
            created_at=now,
            updated_at=now,
            external_matches=[ext_match],
        )

        result = svc._poi_to_response(poi)
        assert len(result.external_matches) == 1
        em = result.external_matches[0]
        assert em.magnitude == 8.5
        assert em.magnitude_band == "V"
        assert em.variability_type is None
        assert em.period_days is None
        assert em.magnitude_max is None
        assert em.magnitude_min is None

    def test_vsx_fields_surfaced(self):
        """VSX match: magnitude, magnitude_max/min, period_days, variability_type surfaced."""
        from datetime import UTC, datetime

        db = AsyncMock()
        svc = DiscoveryService(db=db)
        now = datetime.now(UTC)

        ext_poi = SimpleNamespace(
            external_id="vsx:RR Lyr",
            source="vsx",
            name="RR Lyr",
            object_type="Variable Star",
            magnitude=7.06,
            variability_type="RRAB",
            properties={
                "magnitude_max": 7.06,
                "magnitude_min": 8.12,
                "period_days": 0.5668,
            },
        )
        ext_match = SimpleNamespace(
            external_poi=ext_poi,
            separation_arcsec=2.0,
            confidence=0.9,
        )
        poi = SimpleNamespace(
            id=uuid.uuid4(),
            source_id="s1",
            rule_id=uuid.uuid4(),
            rule_name="r",
            status="new",
            score=80.0,
            ra=0.0,
            dec=0.0,
            source_data={},
            anomalies=[],
            interpretation=None,
            notes=None,
            region=None,
            created_at=now,
            updated_at=now,
            external_matches=[ext_match],
        )

        result = svc._poi_to_response(poi)
        em = result.external_matches[0]
        assert em.magnitude == 7.06
        assert em.variability_type == "RRAB"
        assert em.magnitude_max == 7.06
        assert em.magnitude_min == 8.12
        assert em.period_days == 0.5668
        assert em.magnitude_band is None

    def test_empty_properties_returns_none_fields(self):
        """When properties is empty dict, all property-based fields are None."""
        from datetime import UTC, datetime

        db = AsyncMock()
        svc = DiscoveryService(db=db)
        now = datetime.now(UTC)

        ext_poi = SimpleNamespace(
            external_id="simbad:X",
            source="simbad",
            name="X",
            object_type="Star",
            magnitude=None,
            variability_type=None,
            properties={},
        )
        ext_match = SimpleNamespace(
            external_poi=ext_poi,
            separation_arcsec=3.0,
            confidence=0.5,
        )
        poi = SimpleNamespace(
            id=uuid.uuid4(),
            source_id="s1",
            rule_id=uuid.uuid4(),
            rule_name="r",
            status="new",
            score=50.0,
            ra=0.0,
            dec=0.0,
            source_data={},
            anomalies=[],
            interpretation=None,
            notes=None,
            region=None,
            created_at=now,
            updated_at=now,
            external_matches=[ext_match],
        )

        result = svc._poi_to_response(poi)
        em = result.external_matches[0]
        assert em.magnitude is None
        assert em.magnitude_band is None
        assert em.magnitude_max is None
        assert em.magnitude_min is None
        assert em.period_days is None
        assert em.variability_type is None


class TestRunExternalMatchingExtraData:
    """#485: _run_external_matching must forward extra_data to get_or_create_external_poi."""

    @pytest.mark.asyncio
    async def test_vsx_extra_data_forwarded_as_properties(self):
        """VSX match extra_data should split into variability_type and properties."""
        svc, _, _, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        vsx_match = ExternalMatchResult(
            external_id="vsx:RR Lyr",
            source="vsx",
            name="RR Lyr",
            object_type="Variable Star",
            ra=286.965,
            dec=42.784,
            magnitude=7.06,
            separation_arcsec=1.5,
            confidence=0.95,
            extra_data={
                "variability_type": "RRAB",
                "external_id": "VSX:12345",
                "magnitude_max": 7.06,
                "magnitude_min": 8.12,
                "period_days": 0.5668,
            },
        )

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [vsx_match]})

        await svc._run_external_matching([fake_poi], user_id)

        call_kwargs = svc._ext_poi_repo.get_or_create_external_poi.call_args[1]
        assert call_kwargs["variability_type"] == "RRAB"
        assert call_kwargs["properties"] == {
            "magnitude_max": 7.06,
            "magnitude_min": 8.12,
            "period_days": 0.5668,
        }

    @pytest.mark.asyncio
    async def test_simbad_extra_data_forwarded_as_properties(self):
        """SIMBAD match extra_data should forward magnitude_band as property."""
        svc, _, _, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        simbad_match = ExternalMatchResult(
            external_id="simbad:HD 123",
            source="simbad",
            name="HD 123",
            object_type="Star",
            ra=180.0,
            dec=45.0,
            magnitude=8.5,
            separation_arcsec=1.5,
            confidence=0.95,
            extra_data={"magnitude_band": "V"},
        )

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [simbad_match]})

        await svc._run_external_matching([fake_poi], user_id)

        call_kwargs = svc._ext_poi_repo.get_or_create_external_poi.call_args[1]
        assert call_kwargs["variability_type"] is None
        assert call_kwargs["properties"] == {"magnitude_band": "V"}

    @pytest.mark.asyncio
    async def test_no_extra_data_passes_none_properties(self):
        """Match without extra_data should pass variability_type=None, properties=None."""
        svc, _, _, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        match_no_extra = ExternalMatchResult(
            external_id="simbad:HD 999",
            source="simbad",
            name="HD 999",
            object_type="Star",
            ra=180.0,
            dec=45.0,
            magnitude=10.0,
            separation_arcsec=2.0,
            confidence=0.8,
            extra_data=None,
        )

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [match_no_extra]})

        await svc._run_external_matching([fake_poi], user_id)

        call_kwargs = svc._ext_poi_repo.get_or_create_external_poi.call_args[1]
        assert call_kwargs["variability_type"] is None
        assert call_kwargs["properties"] is None

    @pytest.mark.asyncio
    async def test_extra_data_not_mutated(self):
        """#485: _run_external_matching must not mutate the original extra_data dict."""
        svc, _, _, _, matcher = _build_svc_with_matcher()
        user_id = uuid.uuid4()

        original_extra = {
            "variability_type": "RRAB",
            "external_id": "VSX:12345",
            "period_days": 0.5668,
        }
        vsx_match = ExternalMatchResult(
            external_id="vsx:RR Lyr",
            source="vsx",
            name="RR Lyr",
            object_type="Variable Star",
            ra=286.965,
            dec=42.784,
            magnitude=7.06,
            separation_arcsec=1.5,
            confidence=0.95,
            extra_data=original_extra,
        )

        fake_poi = MagicMock(id=uuid.uuid4(), source_id="src-1")
        matcher.match_pois_batch = AsyncMock(return_value={"src-1": [vsx_match]})

        await svc._run_external_matching([fake_poi], user_id)

        # Original dict must not be mutated
        assert "variability_type" in original_extra
        assert "external_id" in original_extra
        assert original_extra["period_days"] == 0.5668


# -- _sanitize_row (couverture branches numpy) --------------------------------


class TestSanitizeRow:
    """Tests pour la méthode statique _sanitize_row et ses conversions numpy."""

    def test_np_integer_converted_to_int(self):
        """np.integer(42) doit être converti en int natif Python."""
        import numpy as np

        row = {"val": np.int64(42)}
        result = DiscoveryService._sanitize_row(row)
        assert result["val"] == 42
        assert type(result["val"]) is int

    def test_np_float64_converted_to_float(self):
        """np.float64(3.14) doit être converti en float natif Python."""
        import numpy as np

        row = {"val": np.float64(3.14)}
        result = DiscoveryService._sanitize_row(row)
        assert result["val"] == pytest.approx(3.14)
        assert type(result["val"]) is float

    def test_np_nan_converted_to_none(self):
        """np.float64('nan') doit être converti en None."""
        import numpy as np

        row = {"val": np.float64("nan")}
        result = DiscoveryService._sanitize_row(row)
        assert result["val"] is None

    def test_np_array_converted_to_list(self):
        """np.array([1,2,3]) doit être converti en liste Python."""
        import numpy as np

        row = {"val": np.array([1, 2, 3])}
        result = DiscoveryService._sanitize_row(row)
        assert result["val"] == [1, 2, 3]
        assert isinstance(result["val"], list)

    def test_plain_string_unchanged(self):
        """Une chaîne de caractères doit rester inchangée."""
        row = {"val": "hello"}
        result = DiscoveryService._sanitize_row(row)
        assert result["val"] == "hello"

    def test_python_float_nan_converted_to_none(self):
        """Un float Python NaN doit aussi être converti en None."""
        row = {"val": float("nan")}
        result = DiscoveryService._sanitize_row(row)
        assert result["val"] is None


# -- _detect_anomalies (couverture branche exception) -------------------------


class TestDetectAnomalies:
    """Tests pour la méthode statique _detect_anomalies."""

    def test_exception_returns_empty_result(self):
        """Si AnomalyService lève une exception, retourne un résultat vide."""
        with patch("backend.modules.discovery_engine.service.AnomalyService") as MockAnomalySvc:
            mock_instance = MockAnomalySvc.return_value
            mock_instance.analyze_crossmatch_data.side_effect = RuntimeError("boom")

            provider = MagicMock()
            result = DiscoveryService._detect_anomalies([{"source_id": "s1"}], provider)

            assert result == {"source_anomalies": {}, "total_anomalies": 0}

    def test_normal_case_returns_anomaly_data(self):
        """Cas nominal : les anomalies détectées sont retournées."""
        with patch("backend.modules.discovery_engine.service.AnomalyService") as MockAnomalySvc:
            expected = {
                "source_anomalies": {"s1": {"anomalies": [{"type": "outlier"}]}},
                "total_anomalies": 1,
            }
            mock_instance = MockAnomalySvc.return_value
            mock_instance.analyze_crossmatch_data.return_value = expected

            provider = MagicMock()
            result = DiscoveryService._detect_anomalies([{"source_id": "s1"}], provider)

            assert result == expected
            mock_instance.analyze_crossmatch_data.assert_called_once_with([{"source_id": "s1"}])


# -- _get_scan_provenance (couverture branches None) --------------------------


class TestGetScanProvenance:
    """Tests pour _get_scan_provenance et ses branches de dégradation."""

    @pytest.mark.asyncio
    async def test_cache_is_none_returns_none(self):
        """Si self._cache est None, retourne None."""
        db = AsyncMock()
        svc = DiscoveryService(db=db, cache=None, vizier=MagicMock())
        result = await svc._get_scan_provenance(180.0, 45.0, 0.1)
        assert result is None

    @pytest.mark.asyncio
    async def test_vizier_is_none_returns_none(self):
        """Si self._vizier est None, retourne None."""
        db = AsyncMock()
        svc = DiscoveryService(db=db, cache=MagicMock(), vizier=None)
        result = await svc._get_scan_provenance(180.0, 45.0, 0.1)
        assert result is None

    @pytest.mark.asyncio
    async def test_attribute_error_returns_none(self):
        """Si une AttributeError survient dans le traitement, retourne None."""
        db = AsyncMock()
        cache = MagicMock()
        vizier = MagicMock()
        # Provoquer une AttributeError via _cache_key qui n'existe pas
        vizier._cache_key = MagicMock(side_effect=AttributeError("no _cache_key"))
        svc = DiscoveryService(db=db, cache=cache, vizier=vizier)
        result = await svc._get_scan_provenance(180.0, 45.0, 0.1)
        assert result is None


# -- _query_gaia (couverture branches exception/vide) -------------------------


class TestQueryGaia:
    """Tests pour _query_gaia et ses branches d'erreur."""

    @pytest.mark.asyncio
    async def test_exception_raises_service_unavailable(self):
        """Si query_catalog lève une exception, ServiceUnavailableError est levée."""
        svc, _, _, _ = _build_svc()
        assert svc._vizier is not None
        svc._vizier.query_catalog = AsyncMock(side_effect=RuntimeError("catalog down"))

        with pytest.raises(ServiceUnavailableError, match="Catalog query temporarily unavailable"):
            await svc._query_gaia(180.0, 45.0, 0.1)

    @pytest.mark.asyncio
    async def test_empty_dataframe_returns_empty_list(self):
        """Si le résultat est un DataFrame vide, retourne une liste vide."""
        import pandas as pd

        svc, _, _, _ = _build_svc()
        assert svc._vizier is not None
        svc._vizier.query_catalog = AsyncMock(return_value=pd.DataFrame())

        result = await svc._query_gaia(180.0, 45.0, 0.1)
        assert result == []


# -- _poi_to_response avec external_matches peuplé ----------------------------


class TestPoiToResponse:
    """Tests pour _poi_to_response avec des external_matches."""

    def test_poi_with_external_matches_includes_them(self):
        """Un POI avec external_matches peuplé inclut ExternalMatchResponse."""
        from datetime import UTC, datetime

        now = datetime.now(UTC)
        ext_poi = SimpleNamespace(
            external_id="simbad:HD 456",
            source="simbad",
            name="HD 456",
            object_type="Star",
            magnitude=9.2,
            variability_type=None,
            properties={"magnitude_band": "B"},
        )
        ext_match = SimpleNamespace(
            external_poi=ext_poi,
            separation_arcsec=2.5,
            confidence=0.88,
        )
        poi = SimpleNamespace(
            id=uuid.uuid4(),
            source_id="src-ext",
            rule_id=uuid.uuid4(),
            rule_name="test_rule",
            status="new",
            score=65.0,
            ra=100.0,
            dec=-20.0,
            source_data={"mag": 14.0},
            anomalies=[],
            interpretation=None,
            notes=None,
            region="Orion",
            created_at=now,
            updated_at=now,
            external_matches=[ext_match],
        )

        result = DiscoveryService._poi_to_response(poi)

        assert len(result.external_matches) == 1
        em = result.external_matches[0]
        assert em.external_id == "simbad:HD 456"
        assert em.source == "simbad"
        assert em.magnitude == 9.2
        assert em.magnitude_band == "B"
        assert em.separation_arcsec == 2.5
        assert em.confidence == 0.88


# -- _ensure_rule_in_db : IntegrityError (race condition) ---------------------


class TestEnsureRuleInDb:
    """Tests pour _ensure_rule_in_db, branche IntegrityError."""

    @pytest.mark.asyncio
    async def test_integrity_error_fallback_to_find_preset(self):
        """IntegrityError lors de l'insert -> rollback + fallback find_preset_by_name."""
        from sqlalchemy.exc import IntegrityError

        svc, db, _, rule_repo = _build_svc()
        user_id = uuid.uuid4()

        # find_preset_by_name retourne None la première fois, puis la règle au fallback
        fallback_rule = MagicMock(id=uuid.uuid4(), name="High Proper Motion")
        rule_repo.find_preset_by_name = AsyncMock(side_effect=[None, fallback_rule])

        # Préparer un preset qui sera trouvé par get_preset_rules
        fake_condition = SimpleNamespace(field="pmra", operator=">", value=50.0)
        fake_preset = SimpleNamespace(
            id="high_pm",
            name="High Proper Motion",
            conditions=[fake_condition],
            priority=SimpleNamespace(value="high"),
            tags=["motion"],
        )

        with patch(
            "backend.modules.discovery_engine.service.get_preset_rules",
            return_value=[fake_preset],
        ):
            rule_repo.save_rule = AsyncMock(
                side_effect=IntegrityError("dup", params=None, orig=Exception("dup"))
            )

            result = await svc._ensure_rule_in_db("high_pm", "High Proper Motion", user_id)

        assert result == fallback_rule
        db.rollback.assert_awaited_once()
        assert rule_repo.find_preset_by_name.await_count == 2


# -- get_stats (fusion POI + règle) -------------------------------------------


class TestGetStats:
    """Test get_stats : fusion des stats POI et règle."""

    @pytest.mark.asyncio
    async def test_merges_poi_and_rule_stats(self):
        """get_stats fusionne les stats des deux repositories."""
        svc, poi_repo, rule_repo = _build_crud_svc()
        user_id = uuid.uuid4()
        poi_repo.get_poi_stats = AsyncMock(
            return_value={"total": 10, "by_status": {"new": 10}, "avg_score": 55.0}
        )
        rule_repo.get_rule_stats = AsyncMock(return_value={"total": 2, "enabled": 2})

        result = await svc.get_stats(user_id)

        assert result["total"] == 10
        assert result["avg_score"] == 55.0
        assert result["rules"]["total"] == 2
        assert result["rules"]["enabled"] == 2


# -- delete_poi (ownership + délégation) --------------------------------------


class TestDeletePoi:
    """Test delete_poi : vérification ownership puis délégation au repo."""

    @pytest.mark.asyncio
    async def test_deletes_after_ownership_check(self):
        """delete_poi vérifie le propriétaire puis délègue au repository."""
        svc, poi_repo, _ = _build_crud_svc()
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()
        fake_poi = MagicMock(user_id=user_id)
        poi_repo.get_poi = AsyncMock(return_value=fake_poi)
        poi_repo.delete_poi = AsyncMock()

        await svc.delete_poi(poi_id, user_id)

        poi_repo.get_poi.assert_awaited_once_with(poi_id)
        poi_repo.delete_poi.assert_awaited_once_with(poi_id)

    @pytest.mark.asyncio
    async def test_delete_wrong_owner_raises(self):
        """delete_poi lève NotFoundError si le user_id ne correspond pas."""
        svc, poi_repo, _ = _build_crud_svc()
        fake_poi = MagicMock(user_id=uuid.uuid4())
        poi_repo.get_poi = AsyncMock(return_value=fake_poi)

        with pytest.raises(NotFoundError, match="POI not found"):
            await svc.delete_poi(uuid.uuid4(), uuid.uuid4())


# -- interpret_poi (couverture branches LLM) -----------------------------------


class TestInterpretPoi:
    """Tests pour interpret_poi et ses branches d'erreur."""

    @pytest.mark.asyncio
    async def test_llm_is_none_raises_service_unavailable(self):
        """Si self._llm est None, ServiceUnavailableError est levée."""
        db = AsyncMock()
        svc = DiscoveryService(db=db, llm=None)
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()

        # On doit mocker _verify_ownership car il est appelé avant le check LLM
        fake_poi = MagicMock(user_id=user_id)
        svc._poi_repo = MagicMock()
        svc._poi_repo.get_poi = AsyncMock(return_value=fake_poi)

        with pytest.raises(ServiceUnavailableError, match="LLM service unavailable"):
            await svc.interpret_poi(poi_id, user_id)

    @pytest.mark.asyncio
    async def test_llm_not_available_raises_service_unavailable(self):
        """Si self._llm.is_available est False, ServiceUnavailableError est levée."""
        db = AsyncMock()
        llm = MagicMock()
        llm.is_available = False
        svc = DiscoveryService(db=db, llm=llm)
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(user_id=user_id)
        svc._poi_repo = MagicMock()
        svc._poi_repo.get_poi = AsyncMock(return_value=fake_poi)

        with pytest.raises(ServiceUnavailableError, match="LLM service unavailable"):
            await svc.interpret_poi(poi_id, user_id)

    @pytest.mark.asyncio
    async def test_interpret_success(self):
        """Cas nominal : l'interprétation LLM réussit."""
        db = AsyncMock()
        llm = MagicMock()
        llm.is_available = True
        svc = DiscoveryService(db=db, llm=llm)
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(
            user_id=user_id,
            source_id="s1",
            rule_name="r",
            score=80.0,
            ra=0.0,
            dec=0.0,
            anomalies=[],
            source_data={},
        )
        svc._poi_repo = MagicMock()
        svc._poi_repo.get_poi = AsyncMock(return_value=fake_poi)
        svc._poi_repo.update_poi_interpretation = AsyncMock()

        with patch(
            "backend.shared.llm.agents.interpret_anomaly",
            new_callable=AsyncMock,
            return_value="Cet objet présente une variabilité remarquable.",
        ) as mock_interpret:
            result = await svc.interpret_poi(poi_id, user_id)

        assert result["success"] is True
        assert result["interpretation"] == "Cet objet présente une variabilité remarquable."
        svc._poi_repo.update_poi_interpretation.assert_awaited_once_with(
            poi_id, "Cet objet présente une variabilité remarquable."
        )
        # Default lang is "en" when not specified
        mock_interpret.assert_awaited_once()
        _, kwargs = mock_interpret.call_args
        assert kwargs.get("lang") == "en"

    @pytest.mark.asyncio
    async def test_interpret_propagates_lang(self):
        """#541: interpret_poi passes lang to the LLM agent."""
        db = AsyncMock()
        llm = MagicMock()
        llm.is_available = True
        svc = DiscoveryService(db=db, llm=llm)
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(
            user_id=user_id,
            source_id="s1",
            rule_name="r",
            score=80.0,
            ra=0.0,
            dec=0.0,
            anomalies=[],
            source_data={},
        )
        svc._poi_repo = MagicMock()
        svc._poi_repo.get_poi = AsyncMock(return_value=fake_poi)
        svc._poi_repo.update_poi_interpretation = AsyncMock()

        with patch(
            "backend.shared.llm.agents.interpret_anomaly",
            new_callable=AsyncMock,
            return_value="Interprétation en français.",
        ) as mock_interpret:
            result = await svc.interpret_poi(poi_id, user_id, lang="fr")

        assert result["success"] is True
        mock_interpret.assert_awaited_once()
        _, kwargs = mock_interpret.call_args
        assert kwargs["lang"] == "fr"

    @pytest.mark.asyncio
    async def test_interpret_exception_raises_service_unavailable(self):
        """Une exception quelconque dans le pipeline -> ServiceUnavailableError."""
        db = AsyncMock()
        llm = MagicMock()
        llm.is_available = True
        svc = DiscoveryService(db=db, llm=llm)
        poi_id = uuid.uuid4()
        user_id = uuid.uuid4()

        fake_poi = MagicMock(
            user_id=user_id,
            source_id="s1",
            rule_name="r",
            score=80.0,
            ra=0.0,
            dec=0.0,
            anomalies=[],
            source_data={},
        )
        svc._poi_repo = MagicMock()
        svc._poi_repo.get_poi = AsyncMock(return_value=fake_poi)

        with (
            patch(
                "backend.shared.llm.agents.interpret_anomaly",
                new_callable=AsyncMock,
                side_effect=RuntimeError("LLM timeout"),
            ),
            pytest.raises(ServiceUnavailableError, match="Interpretation failed"),
        ):
            await svc.interpret_poi(poi_id, user_id)


# -- scan_region avec gaia_data vide ------------------------------------------


class TestScanRegion:
    """Tests pour scan_region."""

    @pytest.mark.asyncio
    async def test_gaia_data_empty_returns_zero_sources(self):
        """Si gaia_data est vide, retourne un résultat avec 0 sources."""
        svc, _, _, _ = _build_svc()
        user_id = uuid.uuid4()

        assert svc._vizier is not None
        svc._vizier.resolve_object_name = AsyncMock(return_value={"ra": 180.0, "dec": 45.0})

        import pandas as pd

        assert svc._vizier is not None
        svc._vizier.query_catalog = AsyncMock(return_value=pd.DataFrame())

        result = await svc.scan_region(
            ra=None,
            dec=None,
            radius_deg=0.1,
            target="M31",
            user_id=user_id,
            match_external=False,
        )

        assert result["sources_scanned"] == 0
        assert result["anomalies_found"] == 0
        assert result["pois_found"] == 0
        assert result["pois"] == []

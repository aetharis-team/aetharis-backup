"""Tests for discovery_engine Pydantic schemas -- validation, enums, defaults."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from backend.modules.discovery_engine.schemas import (
    BatchPOICreate,
    BatchPOIItem,
    DiscoveryRuleCreate,
    DiscoveryRuleResponse,
    DiscoveryRuleUpdate,
    ExternalMatchResponse,
    InterpretRequest,
    POIListResponse,
    POIResponse,
    POIStatsResponse,
    POIStatus,
    RuleConditionSchema,
    RulePriority,
    ScanRequest,
    ScanResponse,
    StatusUpdateRequest,
)


class TestEnums:
    """POIStatus and RulePriority enums."""

    def test_poi_status_values(self):
        assert POIStatus.NEW == "new"
        assert POIStatus.REVIEWED == "reviewed"
        assert POIStatus.ARCHIVED == "archived"
        assert POIStatus.FALSE_POSITIVE == "false_positive"

    def test_rule_priority_values(self):
        assert RulePriority.LOW == "low"
        assert RulePriority.MEDIUM == "medium"
        assert RulePriority.HIGH == "high"
        assert RulePriority.CRITICAL == "critical"


class TestRuleConditionSchema:
    """Validation for rule conditions."""

    def test_valid_condition(self):
        c = RuleConditionSchema(field="bp_rp", operator=">", value=4.5)
        assert c.field == "bp_rp"
        assert c.operator == ">"
        assert c.value == 4.5

    def test_between_operator_list_value(self):
        c = RuleConditionSchema(field="bp_rp", operator="between", value=[-0.5, 5.0])
        assert c.value == [-0.5, 5.0]

    def test_is_null_operator_no_value(self):
        c = RuleConditionSchema(field="j_mag", operator="is_null")
        assert c.value is None

    def test_invalid_operator_rejected(self):
        with pytest.raises(ValidationError):
            RuleConditionSchema(field="x", operator="LIKE", value=1)

    def test_empty_field_rejected(self):
        with pytest.raises(ValidationError):
            RuleConditionSchema(field="", operator=">", value=1)

    def test_optional_catalog(self):
        c = RuleConditionSchema(field="x", operator=">", value=1, catalog="gaia")
        assert c.catalog == "gaia"


class TestDiscoveryRuleCreate:
    """Validation for rule creation."""

    def test_valid_creation(self):
        r = DiscoveryRuleCreate(
            name="my_rule",
            conditions=[RuleConditionSchema(field="bp_rp", operator=">", value=4.5)],
            priority=RulePriority.HIGH,
            tags=["stellar"],
        )
        assert r.name == "my_rule"
        assert r.priority == RulePriority.HIGH
        assert len(r.conditions) == 1

    def test_default_priority_medium(self):
        r = DiscoveryRuleCreate(
            name="r", conditions=[RuleConditionSchema(field="x", operator=">", value=1)]
        )
        assert r.priority == RulePriority.MEDIUM

    def test_empty_name_rejected(self):
        with pytest.raises(ValidationError):
            DiscoveryRuleCreate(
                name="", conditions=[RuleConditionSchema(field="x", operator=">", value=1)]
            )

    def test_name_too_long_rejected(self):
        with pytest.raises(ValidationError):
            DiscoveryRuleCreate(
                name="a" * 101,
                conditions=[RuleConditionSchema(field="x", operator=">", value=1)],
            )

    def test_empty_conditions_rejected(self):
        with pytest.raises(ValidationError):
            DiscoveryRuleCreate(name="r", conditions=[])

    def test_default_tags_empty(self):
        r = DiscoveryRuleCreate(
            name="r", conditions=[RuleConditionSchema(field="x", operator=">", value=1)]
        )
        assert r.tags == []


class TestDiscoveryRuleUpdate:
    """Partial update validation."""

    def test_all_none_valid(self):
        u = DiscoveryRuleUpdate()
        assert u.name is None
        assert u.conditions is None

    def test_partial_update(self):
        u = DiscoveryRuleUpdate(name="new_name", priority=RulePriority.LOW)
        assert u.name == "new_name"
        assert u.priority == RulePriority.LOW


class TestScanRequest:
    """Scan request validation."""

    def test_valid_target(self):
        s = ScanRequest(target="M31")
        assert s.target == "M31"
        assert s.ra is None

    def test_valid_coordinates(self):
        s = ScanRequest(ra=180.0, dec=45.0)
        assert s.ra == 180.0
        assert s.dec == 45.0

    def test_ra_out_of_range(self):
        with pytest.raises(ValidationError):
            ScanRequest(ra=361.0, dec=0.0)

    def test_dec_out_of_range(self):
        with pytest.raises(ValidationError):
            ScanRequest(ra=0.0, dec=91.0)

    def test_default_radius(self):
        s = ScanRequest(ra=0.0, dec=0.0)
        assert s.radius_deg == 0.1

    def test_match_external_default_false(self):
        s = ScanRequest(ra=0.0, dec=0.0)
        assert s.match_external is False


class TestStatusUpdateRequest:
    """Status update validation."""

    def test_valid_status(self):
        s = StatusUpdateRequest(status=POIStatus.REVIEWED, notes="OK")
        assert s.status == POIStatus.REVIEWED
        assert s.notes == "OK"

    def test_invalid_status_rejected(self):
        with pytest.raises(ValidationError):
            StatusUpdateRequest(status="nonexistent")


class TestBatchPOICreate:
    """Batch creation validation."""

    def test_valid_batch(self):
        item = BatchPOIItem(
            source_id="Gaia DR3 111",
            ra=180.0,
            dec=45.0,
            rule_id="preset_wd",
            rule_name="White Dwarf Hunt",
            score=75.0,
            source_data={"phot_g_mean_mag": 14.5},
            anomalies=[],
        )
        batch = BatchPOICreate(pois=[item])
        assert len(batch.pois) == 1

    def test_empty_pois_rejected(self):
        with pytest.raises(ValidationError):
            BatchPOICreate(pois=[])

    def test_score_range_0_100(self):
        with pytest.raises(ValidationError):
            BatchPOIItem(
                source_id="x",
                ra=0,
                dec=0,
                rule_id="r",
                rule_name="r",
                score=101,
                source_data={},
            )

    def test_score_negative_rejected(self):
        with pytest.raises(ValidationError):
            BatchPOIItem(
                source_id="x",
                ra=0,
                dec=0,
                rule_id="r",
                rule_name="r",
                score=-1,
                source_data={},
            )


class TestResponseSchemas:
    """Response schema construction."""

    def test_discovery_rule_response(self):
        r = DiscoveryRuleResponse(
            id=uuid.uuid4(),
            name="test",
            conditions=[],
            priority="high",
            enabled=True,
            is_preset=False,
            tags=[],
            created_at=datetime.now(UTC),
        )
        assert r.is_preset is False

    def test_poi_response(self):
        p = POIResponse(
            id=uuid.uuid4(),
            source_id="s1",
            rule_id=uuid.uuid4(),
            rule_name="r1",
            status="new",
            score=50.0,
            ra=10.0,
            dec=20.0,
            source_data={},
            anomalies=[],
            created_at=datetime.now(UTC),
        )
        assert p.external_matches == []

    def test_poi_list_response(self):
        r = POIListResponse(total=0, pois=[])
        assert r.total == 0

    def test_scan_response(self):
        r = ScanResponse(success=True, sources_scanned=100, anomalies_found=5, pois_found=3)
        assert r.success is True

    def test_stats_response(self):
        r = POIStatsResponse(
            total=42,
            by_status={"new": 30},
            avg_score=65.0,
            rules={"preset_count": 6, "custom_count": 0},
        )
        assert r.total == 42

    def test_external_match_response(self):
        r = ExternalMatchResponse(
            external_id="SIMBAD:HD123",
            source="simbad",
            name="HD 123",
            separation_arcsec=1.5,
            confidence=0.95,
        )
        assert r.confidence == 0.95

    def test_interpret_request_defaults(self):
        r = InterpretRequest()
        assert r.force is False

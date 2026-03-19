"""Tests for RulesService -- preset rules, evaluation, operators, scoring."""

import pandas as pd
import pytest

from backend.modules.discovery_engine.rule_evaluator import RuleEvaluator
from backend.modules.discovery_engine.rule_types import DiscoveryRule, POIResult, RuleCondition
from backend.modules.discovery_engine.rules_service import (
    RulesService,
    compute_poi_score,
    get_preset_rules,
)
from backend.modules.discovery_engine.schemas import RulePriority

# -- Preset rules -----------------------------------------------------------


class TestPresetRules:
    """Preset rule availability and structure."""

    def test_six_presets_available(self):
        presets = get_preset_rules()
        assert len(presets) == 6

    def test_preset_ids_unique(self):
        presets = get_preset_rules()
        ids = [r.id for r in presets]
        assert len(ids) == len(set(ids))

    def test_preset_names(self):
        presets = get_preset_rules()
        names = {r.id: r.name for r in presets}
        assert names["preset_wd"] == "White Dwarf Hunt"
        assert names["preset_red"] == "Red Outliers"
        assert names["preset_phot"] == "Photometric Mismatch"
        assert names["preset_miss"] == "Missing Crossmatch"
        assert names["preset_hpm"] == "High Proper Motion"
        assert names["preset_color"] == "Color Outliers"

    def test_all_presets_enabled(self):
        presets = get_preset_rules()
        assert all(r.enabled for r in presets)
        assert all(r.is_preset for r in presets)

    def test_preset_priorities(self):
        presets = get_preset_rules()
        by_id = {r.id: r for r in presets}
        assert by_id["preset_wd"].priority == RulePriority.HIGH
        assert by_id["preset_red"].priority == RulePriority.MEDIUM
        assert by_id["preset_phot"].priority == RulePriority.HIGH
        assert by_id["preset_miss"].priority == RulePriority.MEDIUM
        assert by_id["preset_hpm"].priority == RulePriority.MEDIUM
        assert by_id["preset_color"].priority == RulePriority.LOW

    def test_preset_tags_not_empty(self):
        presets = get_preset_rules()
        for r in presets:
            assert len(r.tags) > 0

    def test_regression_F287_preset_defs_data_structure(self):
        """F-287: Rule definitions stored as data structure, factory builds them."""
        from backend.modules.discovery_engine.rules_service import _PRESET_RULE_DEFS

        assert len(_PRESET_RULE_DEFS) == 6
        for rule_def in _PRESET_RULE_DEFS:
            assert "id" in rule_def
            assert "name" in rule_def
            assert "conditions" in rule_def
            assert isinstance(rule_def["conditions"], list)

    def test_regression_F287_build_condition_with_formulas(self):
        """F-287: _build_condition resolves formula values."""
        from unittest.mock import MagicMock

        from backend.modules.discovery_engine.rules_service import _build_condition

        formulas = MagicMock()
        formulas.get_coefficient.return_value = 42.0
        cond = _build_condition(
            {"field": "parallax", "operator": ">", "formula_key": "k", "param": "p", "default": 10},
            formulas,
        )
        assert cond.value == 42.0
        assert cond.field == "parallax"


# -- Scoring -----------------------------------------------------------------


class TestScoring:
    """compute_poi_score function."""

    def test_base_score_by_priority(self):
        assert compute_poi_score(RulePriority.LOW) >= 20
        assert compute_poi_score(RulePriority.MEDIUM) >= 30
        assert compute_poi_score(RulePriority.HIGH) >= 35
        assert compute_poi_score(RulePriority.CRITICAL) >= 40

    def test_higher_priority_higher_score(self):
        low = compute_poi_score(RulePriority.LOW, sigma=5)
        med = compute_poi_score(RulePriority.MEDIUM, sigma=5)
        high = compute_poi_score(RulePriority.HIGH, sigma=5)
        assert low < med < high

    def test_sigma_contribution(self):
        base = compute_poi_score(RulePriority.MEDIUM, sigma=0)
        with_sigma = compute_poi_score(RulePriority.MEDIUM, sigma=5)
        assert with_sigma > base

    def test_sigma_capped_at_30(self):
        s10 = compute_poi_score(RulePriority.LOW, sigma=10)
        s100 = compute_poi_score(RulePriority.LOW, sigma=100)
        assert s10 == s100

    def test_rarity_contribution(self):
        rare = compute_poi_score(RulePriority.MEDIUM, rarity_factor=1.0)
        common = compute_poi_score(RulePriority.MEDIUM, rarity_factor=0.0)
        assert rare > common

    def test_freshness_decays(self):
        fresh = compute_poi_score(RulePriority.MEDIUM, freshness_hours=0)
        old = compute_poi_score(RulePriority.MEDIUM, freshness_hours=24)
        assert fresh > old

    def test_score_clamped_0_100(self):
        score = compute_poi_score(RulePriority.CRITICAL, sigma=100, rarity_factor=1.0)
        assert score <= 100
        assert score >= 0

    def test_string_priority_accepted(self):
        score = compute_poi_score("high", sigma=5)
        assert score > 0


# -- RulesService management ------------------------------------------------


class TestRulesServiceManagement:
    """Add, remove, toggle rules."""

    def test_default_uses_presets(self):
        svc = RulesService()
        assert len(svc.rules) == 6

    def test_custom_rules(self):
        svc = RulesService(rules=[])
        assert len(svc.rules) == 0

    def test_add_rule(self):
        svc = RulesService(rules=[])
        rule = DiscoveryRule(
            id="custom_1",
            name="Custom",
            description="",
            conditions=[RuleCondition(field="x", operator=">", value=1)],
        )
        svc.add_rule(rule)
        assert len(svc.rules) == 1

    def test_remove_rule(self):
        svc = RulesService()
        assert svc.remove_rule("preset_wd") is True
        assert len(svc.rules) == 5

    def test_remove_nonexistent(self):
        svc = RulesService()
        assert svc.remove_rule("nonexistent") is False

    def test_toggle_rule(self):
        svc = RulesService()
        new_state = svc.toggle_rule("preset_wd")
        assert new_state is False
        new_state = svc.toggle_rule("preset_wd")
        assert new_state is True

    def test_toggle_nonexistent(self):
        svc = RulesService()
        assert svc.toggle_rule("nonexistent") is None

    def test_get_enabled_rules(self):
        svc = RulesService()
        svc.toggle_rule("preset_wd")
        enabled = svc.get_enabled_rules()
        assert len(enabled) == 5
        assert all(r.id != "preset_wd" for r in enabled)


# -- Source assessment -------------------------------------------------------


class TestSourceAssessment:
    """Single source assessment."""

    def test_white_dwarf_match(self):
        svc = RulesService()
        source = {
            "parallax": 50,
            "bp_rp": 0.1,
            "phot_g_mean_mag": 15,
            "pmra": 10,
            "pmdec": 5,
        }
        matches = svc.evaluate_source(source)
        rule_ids = [r.id for r, _ in matches]
        assert "preset_wd" in rule_ids

    def test_red_outlier_match(self):
        svc = RulesService()
        source = {"bp_rp": 5.5, "pmra": 0, "pmdec": 0}
        matches = svc.evaluate_source(source)
        rule_ids = [r.id for r, _ in matches]
        assert "preset_red" in rule_ids
        assert "preset_color" in rule_ids  # bp_rp > 5.0

    def test_photometric_mismatch(self):
        svc = RulesService()
        source = {"bp_rp": 1.0, "pmra": 0, "pmdec": 0}
        anomalies = [{"anomaly_type": "photometric", "sigma": 7.5}]
        matches = svc.evaluate_source(source, anomalies)
        rule_ids = [r.id for r, _ in matches]
        assert "preset_phot" in rule_ids

    def test_missing_crossmatch(self):
        svc = RulesService()
        source = {"phot_g_mean_mag": 12, "j_mag": None, "bp_rp": 1.0, "pmra": 0, "pmdec": 0}
        matches = svc.evaluate_source(source)
        rule_ids = [r.id for r, _ in matches]
        assert "preset_miss" in rule_ids

    def test_high_proper_motion(self):
        svc = RulesService()
        source = {"pmra": 200, "pmdec": 200, "bp_rp": 1.0}
        matches = svc.evaluate_source(source)
        rule_ids = [r.id for r, _ in matches]
        assert "preset_hpm" in rule_ids

    def test_no_match_normal_source(self):
        svc = RulesService()
        source = {
            "parallax": 5,
            "bp_rp": 1.5,
            "phot_g_mean_mag": 16,
            "pmra": 5,
            "pmdec": 3,
            "j_mag": 14,
        }
        matches = svc.evaluate_source(source)
        assert len(matches) == 0

    def test_disabled_rule_skipped(self):
        svc = RulesService()
        svc.toggle_rule("preset_red")
        source = {"bp_rp": 5.5, "pmra": 0, "pmdec": 0}
        matches = svc.evaluate_source(source)
        rule_ids = [r.id for r, _ in matches]
        assert "preset_red" not in rule_ids


# -- Enrichment --------------------------------------------------------------


class TestEnrichment:
    """Source enrichment with computed fields."""

    def test_pm_total_computed(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({"pmra": 3, "pmdec": 4})
        assert enriched["_pm_total"] == pytest.approx(5.0)

    def test_pm_total_zero_when_missing(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({})
        assert enriched["_pm_total"] == 0.0

    def test_photometric_sigma_from_anomalies(self):
        ev = RuleEvaluator()
        anomalies = [
            {"anomaly_type": "photometric", "sigma": 3.0},
            {"anomaly_type": "photometric", "sigma": 7.0},
            {"anomaly_type": "color", "sigma": 10.0},
        ]
        enriched = ev.enrich_source({}, anomalies)
        assert enriched["_photometric_sigma"] == 7.0

    def test_photometric_sigma_zero_no_anomalies(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({})
        assert enriched["_photometric_sigma"] == 0.0

    def test_color_outlier_blue(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({"bp_rp": -1.0})
        assert enriched["_color_outlier"] is True

    def test_color_outlier_red(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({"bp_rp": 6.0})
        assert enriched["_color_outlier"] is True

    def test_color_normal(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({"bp_rp": 1.5})
        assert enriched["_color_outlier"] is False

    def test_color_outlier_missing_bp_rp(self):
        ev = RuleEvaluator()
        enriched = ev.enrich_source({})
        assert enriched["_color_outlier"] is False


# -- Operators ---------------------------------------------------------------


class TestOperators:
    """Individual operator checks."""

    def _check(self, operator, value, source_val):
        ev = RuleEvaluator()
        cond = RuleCondition(field="x", operator=operator, value=value)
        return ev.evaluate_condition(cond, {"x": source_val})

    def test_gt(self):
        matched, sigma = self._check(">", 10, 15)
        assert matched is True
        assert sigma > 0

    def test_gt_fail(self):
        matched, _ = self._check(">", 10, 5)
        assert matched is False

    def test_lt(self):
        matched, sigma = self._check("<", 10, 5)
        assert matched is True
        assert sigma > 0

    def test_gte(self):
        matched, _ = self._check(">=", 10, 10)
        assert matched is True

    def test_lte(self):
        matched, _ = self._check("<=", 10, 10)
        assert matched is True

    def test_eq_numeric(self):
        matched, sigma = self._check("==", 5, 5.0)
        assert matched is True
        assert sigma == 3.0

    def test_eq_bool(self):
        ev = RuleEvaluator()
        cond = RuleCondition(field="x", operator="==", value=True)
        matched, _ = ev.evaluate_condition(cond, {"x": True})
        assert matched is True

    def test_neq(self):
        matched, sigma = self._check("!=", 5, 10)
        assert matched is True
        assert sigma == 3.0

    def test_between(self):
        matched, sigma = self._check("between", [0, 10], 8)
        assert matched is True
        assert sigma > 0

    def test_between_outside(self):
        matched, _ = self._check("between", [0, 10], 15)
        assert matched is False

    def test_is_null_none(self):
        matched, sigma = self._check("is_null", None, None)
        assert matched is True
        assert sigma == 3.0

    def test_is_null_nan(self):
        matched, _ = self._check("is_null", None, float("nan"))
        assert matched is True

    def test_is_null_empty_string(self):
        matched, _ = self._check("is_null", None, "")
        assert matched is True

    def test_is_null_with_value(self):
        matched, _ = self._check("is_null", None, 42)
        assert matched is False

    def test_not_null(self):
        matched, sigma = self._check("not_null", None, 42)
        assert matched is True
        assert sigma == 2.5

    def test_not_null_fail(self):
        matched, _ = self._check("not_null", None, None)
        assert matched is False

    def test_null_field_numeric_op_returns_false(self):
        matched, _ = self._check(">", 10, None)
        assert matched is False


# -- DataFrame checks -------------------------------------------------------


class TestDataFrameChecks:
    """Batch checks on DataFrame."""

    def test_basic_dataframe(self):
        svc = RulesService()
        df = pd.DataFrame(
            [
                {
                    "source_id": "s1",
                    "bp_rp": 5.5,
                    "ra": 10.0,
                    "dec": 20.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 1,
                    "phot_g_mean_mag": 16,
                },
            ]
        )
        results = svc.evaluate_dataframe(df)
        assert len(results) >= 1
        assert all(isinstance(r, POIResult) for r in results)

    def test_multiple_sources(self):
        svc = RulesService()
        df = pd.DataFrame(
            [
                {
                    "source_id": "s1",
                    "bp_rp": 5.5,
                    "ra": 10.0,
                    "dec": 20.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 1,
                    "phot_g_mean_mag": 16,
                },
                {
                    "source_id": "s2",
                    "bp_rp": 1.0,
                    "ra": 11.0,
                    "dec": 21.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 1,
                    "phot_g_mean_mag": 16,
                    "j_mag": 14,
                },
            ]
        )
        results = svc.evaluate_dataframe(df)
        assert len(results) >= 1
        assert results[0].source_id == "s1"

    def test_dedup_best_score(self):
        """Same source matching multiple rules keeps the best score."""
        svc = RulesService()
        df = pd.DataFrame(
            [
                {
                    "source_id": "s1",
                    "bp_rp": 5.5,
                    "ra": 10.0,
                    "dec": 20.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 1,
                    "phot_g_mean_mag": 16,
                },
            ]
        )
        results = svc.evaluate_dataframe(df)
        source_ids = [r.source_id for r in results]
        assert source_ids.count("s1") == 1

    def test_sorted_by_score(self):
        svc = RulesService()
        df = pd.DataFrame(
            [
                {
                    "source_id": "s1",
                    "bp_rp": 5.5,
                    "ra": 10.0,
                    "dec": 20.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 1,
                    "phot_g_mean_mag": 16,
                },
                {
                    "source_id": "s2",
                    "bp_rp": 0.1,
                    "ra": 11.0,
                    "dec": 21.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 50,
                    "phot_g_mean_mag": 15,
                },
            ]
        )
        results = svc.evaluate_dataframe(df)
        if len(results) >= 2:
            assert results[0].score >= results[1].score

    def test_empty_dataframe(self):
        svc = RulesService()
        df = pd.DataFrame()
        results = svc.evaluate_dataframe(df)
        assert results == []

    def test_with_anomalies(self):
        svc = RulesService()
        df = pd.DataFrame(
            [
                {
                    "source_id": "s1",
                    "bp_rp": 1.0,
                    "ra": 10.0,
                    "dec": 20.0,
                    "pmra": 0,
                    "pmdec": 0,
                    "parallax": 1,
                    "phot_g_mean_mag": 16,
                },
            ]
        )
        anomalies = {"s1": [{"anomaly_type": "photometric", "sigma": 8.0}]}
        results = svc.evaluate_dataframe(df, anomalies)
        assert len(results) >= 1
        rule_ids = [r.rule_id for r in results]
        assert "preset_phot" in rule_ids


# -- Edge cases --------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and type conversions."""

    def test_nan_value_treated_as_null(self):
        ev = RuleEvaluator()
        cond = RuleCondition(field="x", operator=">", value=5)
        matched, _ = ev.evaluate_condition(cond, {"x": float("nan")})
        assert matched is False

    def test_string_numeric_value(self):
        ev = RuleEvaluator()
        cond = RuleCondition(field="x", operator=">", value=5)
        matched, _ = ev.evaluate_condition(cond, {"x": "10"})
        assert matched is True

    def test_catalog_prefix(self):
        ev = RuleEvaluator()
        cond = RuleCondition(field="mag", operator=">", value=10, catalog="sdss")
        matched, _ = ev.evaluate_condition(cond, {"sdss_mag": 15})
        assert matched is True

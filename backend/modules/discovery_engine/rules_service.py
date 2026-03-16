"""Rules evaluation service for the Discovery Engine.

Stateless service that evaluates astronomical sources against configurable
discovery rules to identify Points of Interest (POIs).

Ported from App-RefactorV3/src/services/discovery/rules_engine.py with
singleton removed (FastAPI Depends instead).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NamedTuple

from backend.modules.discovery_engine.schemas import RulePriority

if TYPE_CHECKING:
    import pandas as pd

    from backend.shared.formula_provider import FormulaProvider

logger = logging.getLogger(__name__)


# -- Data structures ---------------------------------------------------------


@dataclass
class RuleCondition:
    """A single condition for rule evaluation."""

    field: str
    operator: str
    value: float | list[float] | bool | None = None
    catalog: str | None = None


@dataclass
class DiscoveryRule:
    """A discovery rule with conditions and metadata."""

    id: str
    name: str
    description: str
    conditions: list[RuleCondition]
    priority: RulePriority = RulePriority.MEDIUM
    enabled: bool = True
    is_preset: bool = False
    tags: list[str] = field(default_factory=list)


@dataclass
class POIResult:
    """Result of rule evaluation for a single source."""

    source_id: str
    rule_id: str
    rule_name: str
    score: float
    ra: float
    dec: float
    source_data: dict[str, Any]
    anomalies: list[dict[str, Any]]


# -- Scoring -----------------------------------------------------------------


def compute_poi_score(
    rule_priority: RulePriority | str,
    sigma: float = 0.0,
    rarity_factor: float = 1.0,
    freshness_hours: float = 0.0,
) -> float:
    """Compute POI interest score (0-100).

    Components:
    - Rule priority: 20-40 base points
    - Sigma deviation: 0-30 points
    - Rarity: 0-20 points
    - Freshness: 0-10 points (decays over 24h)
    """
    priority_scores = {
        RulePriority.LOW: 20,
        RulePriority.MEDIUM: 30,
        RulePriority.HIGH: 35,
        RulePriority.CRITICAL: 40,
    }
    # Accept string values too
    if isinstance(rule_priority, str):
        rule_priority = RulePriority(rule_priority)
    base_score = priority_scores.get(rule_priority, 25)

    sigma_score = min(sigma / 10 * 30, 30)
    rarity_score = rarity_factor * 20

    if freshness_hours <= 0:
        freshness_score = 10.0
    elif freshness_hours >= 24:
        freshness_score = 0.0
    else:
        freshness_score = 10.0 * (1 - freshness_hours / 24)

    total = base_score + sigma_score + rarity_score + freshness_score
    return min(max(round(total, 1), 0), 100)


# -- Preset rules ------------------------------------------------------------


def _fc(formulas: FormulaProvider | None, key: str, param: str, default: Any) -> Any:
    """Get coefficient from FormulaProvider or return default."""
    if formulas is not None:
        return formulas.get_coefficient(key, param, default)
    return default


_PRESET_RULE_DEFS: list[dict[str, Any]] = [
    {
        "id": "preset_wd",
        "name": "White Dwarf Hunt",
        "description": "Find nearby white dwarf candidates based on parallax and blue colors",
        "conditions": [
            {
                "field": "parallax",
                "operator": ">",
                "formula_key": "discovery_engine.white_dwarf_hunt",
                "param": "parallax_min",
                "default": 20,
            },
            {
                "field": "bp_rp",
                "operator": "<",
                "formula_key": "discovery_engine.white_dwarf_hunt",
                "param": "bp_rp_max",
                "default": 0.5,
            },
            {
                "field": "phot_g_mean_mag",
                "operator": ">",
                "formula_key": "discovery_engine.white_dwarf_hunt",
                "param": "g_mag_min",
                "default": 10,
            },
        ],
        "priority": RulePriority.HIGH,
        "tags": ["stellar", "white_dwarf", "nearby"],
    },
    {
        "id": "preset_red",
        "name": "Red Outliers",
        "description": "Find extremely red objects (cool stars, dusty sources, distant galaxies)",
        "conditions": [
            {
                "field": "bp_rp",
                "operator": ">",
                "formula_key": "discovery_engine.red_outliers",
                "param": "bp_rp_min",
                "default": 4.5,
            },
        ],
        "priority": RulePriority.MEDIUM,
        "tags": ["color", "red", "cool"],
    },
    {
        "id": "preset_phot",
        "name": "Photometric Mismatch",
        "description": "Sources with significant photometric discordances between catalogs",
        "conditions": [
            {
                "field": "_photometric_sigma",
                "operator": ">",
                "formula_key": "discovery_engine.photometric_mismatch",
                "param": "sigma_threshold",
                "default": 5,
            },
        ],
        "priority": RulePriority.HIGH,
        "tags": ["anomaly", "photometry", "variable"],
    },
    {
        "id": "preset_miss",
        "name": "Missing Crossmatch",
        "description": "Bright Gaia sources without expected 2MASS counterpart",
        "conditions": [
            {
                "field": "phot_g_mean_mag",
                "operator": "<",
                "formula_key": "discovery_engine.missing_crossmatch",
                "param": "g_mag_max",
                "default": 14,
            },
            {"field": "j_mag", "operator": "is_null"},
        ],
        "priority": RulePriority.MEDIUM,
        "tags": ["anomaly", "missing", "crossmatch"],
    },
    {
        "id": "preset_hpm",
        "name": "High Proper Motion",
        "description": "Stars with high proper motion (fast-moving, likely nearby)",
        "conditions": [
            {
                "field": "_pm_total",
                "operator": ">",
                "formula_key": "discovery_engine.high_proper_motion",
                "param": "pm_total_min",
                "default": 200,
            },
        ],
        "priority": RulePriority.MEDIUM,
        "tags": ["kinematic", "nearby", "proper_motion"],
    },
    {
        "id": "preset_color",
        "name": "Color Outliers",
        "description": "Objects with unusual colors outside normal stellar locus",
        "conditions": [
            {"field": "_color_outlier", "operator": "==", "value": True},
        ],
        "priority": RulePriority.LOW,
        "tags": ["color", "outlier", "unusual"],
    },
]


def _build_condition(cond_def: dict[str, Any], formulas: FormulaProvider | None) -> RuleCondition:
    """Build a RuleCondition from a definition dict, resolving formula values."""
    if "formula_key" in cond_def:
        value = _fc(formulas, cond_def["formula_key"], cond_def["param"], cond_def["default"])
    else:
        value = cond_def.get("value")
    return RuleCondition(
        field=cond_def["field"],
        operator=cond_def["operator"],
        value=value,
        catalog=cond_def.get("catalog"),
    )


def get_preset_rules(formulas: FormulaProvider | None = None) -> list[DiscoveryRule]:
    """Return the 6 built-in preset discovery rules."""
    return [
        DiscoveryRule(
            id=rule_def["id"],
            name=rule_def["name"],
            description=rule_def["description"],
            conditions=[_build_condition(c, formulas) for c in rule_def["conditions"]],
            priority=rule_def["priority"],
            is_preset=True,
            tags=rule_def["tags"],
        )
        for rule_def in _PRESET_RULE_DEFS
    ]


class _ConditionContext(NamedTuple):
    """Parsed values shared across condition evaluators."""

    actual: Any
    actual_val: float
    expected: Any
    exp_f: float


# -- Rules Service -----------------------------------------------------------


class RulesService:
    """Stateless rules evaluation engine."""

    def __init__(
        self,
        rules: list[DiscoveryRule] | None = None,
        formulas: FormulaProvider | None = None,
    ) -> None:
        self.rules = rules if rules is not None else get_preset_rules(formulas)

    def get_preset_rules(self) -> list[DiscoveryRule]:
        """Return the preset rules."""
        return [r for r in self.rules if r.is_preset]

    def get_enabled_rules(self) -> list[DiscoveryRule]:
        """Return all enabled rules."""
        return [r for r in self.rules if r.enabled]

    def add_rule(self, rule: DiscoveryRule) -> None:
        """Add a rule to the engine."""
        self.rules.append(rule)

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a rule by ID. Returns True if removed."""
        initial = len(self.rules)
        self.rules = [r for r in self.rules if r.id != rule_id]
        return len(self.rules) < initial

    def toggle_rule(self, rule_id: str) -> bool | None:
        """Toggle rule enabled state. Returns new state or None if not found."""
        for rule in self.rules:
            if rule.id == rule_id:
                rule.enabled = not rule.enabled
                return rule.enabled
        return None

    def evaluate_source(
        self, source: dict[str, Any], anomalies: list[dict[str, Any]] | None = None
    ) -> list[tuple[DiscoveryRule, float]]:
        """Evaluate a single source against all enabled rules.

        Returns list of (rule, sigma) tuples for matching rules.
        """
        matches = []
        enriched = self._enrich_source(source, anomalies)

        for rule in self.get_enabled_rules():
            matched, sigma = self._evaluate_rule(rule, enriched)
            if matched:
                matches.append((rule, sigma))

        return matches

    def evaluate_dataframe(
        self,
        df: pd.DataFrame,
        anomalies_by_source: dict[str, list[dict[str, Any]]] | None = None,
    ) -> list[POIResult]:
        """Evaluate all sources in a DataFrame against enabled rules.

        Returns list of POIResult for matching sources, sorted by score desc.
        """
        pois: list[POIResult] = []
        pois_by_source: dict[str, POIResult] = {}
        anomalies_by_source = anomalies_by_source or {}

        records = df.to_dict(orient="records")
        indices = df.index.tolist()

        for i, source in enumerate(records):
            source_id = str(source.get("source_id", indices[i]))
            source_anomalies = anomalies_by_source.get(source_id, [])

            matches = self.evaluate_source(source, source_anomalies)

            for rule, sigma in matches:
                score = compute_poi_score(rule.priority, sigma)
                existing = pois_by_source.get(source_id)
                if existing:
                    if score > existing.score:
                        existing.rule_id = rule.id
                        existing.rule_name = rule.name
                        existing.score = score
                else:
                    poi = POIResult(
                        source_id=source_id,
                        rule_id=rule.id,
                        rule_name=rule.name,
                        score=score,
                        ra=float(source.get("ra", 0)),
                        dec=float(source.get("dec", 0)),
                        source_data=source,
                        anomalies=source_anomalies,
                    )
                    pois.append(poi)
                    pois_by_source[source_id] = poi

        pois.sort(key=lambda p: p.score, reverse=True)
        return pois

    def _enrich_source(
        self, source: dict[str, Any], anomalies: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """Enrich source with computed fields (_pm_total, _photometric_sigma, _color_outlier)."""
        enriched = dict(source)

        pmra = _safe_float(source.get("pmra", 0)) or 0.0
        pmdec = _safe_float(source.get("pmdec", 0)) or 0.0
        enriched["_pm_total"] = math.sqrt(pmra**2 + pmdec**2)

        max_phot_sigma = 0.0
        if anomalies:
            for anom in anomalies:
                if anom.get("anomaly_type") == "photometric":
                    sigma = _safe_float(anom.get("sigma", 0)) or 0.0
                    max_phot_sigma = max(max_phot_sigma, sigma)
        enriched["_photometric_sigma"] = max_phot_sigma

        bp_rp = _safe_float(source.get("bp_rp"))
        if bp_rp is not None:
            enriched["_color_outlier"] = bp_rp < -0.5 or bp_rp > 5.0
        else:
            enriched["_color_outlier"] = False

        return enriched

    def _evaluate_rule(self, rule: DiscoveryRule, source: dict[str, Any]) -> tuple[bool, float]:
        """Evaluate a rule (AND logic on all conditions). Returns (matched, max_sigma)."""
        max_sigma = 0.0

        for condition in rule.conditions:
            result, sigma = self._evaluate_condition(condition, source)
            if not result:
                return (False, 0.0)
            max_sigma = max(max_sigma, sigma)

        return (True, max_sigma)

    def _evaluate_condition(
        self, condition: RuleCondition, source: dict[str, Any]
    ) -> tuple[bool, float]:
        """Evaluate a single condition. Returns (matched, sigma)."""
        field_name = condition.field
        operator = condition.operator
        expected = condition.value

        field_key = f"{condition.catalog}_{field_name}" if condition.catalog else field_name
        actual = source.get(field_key)

        if operator in ("is_null", "not_null"):
            return self._eval_null_check(operator, actual)

        actual_val = _safe_float(actual)
        if actual_val is None:
            return (False, 0.0)

        exp_f = (
            float(expected)
            if isinstance(expected, (int, float)) and not isinstance(expected, bool)
            else 0.0
        )
        ctx = _ConditionContext(
            actual=actual, actual_val=actual_val, expected=expected, exp_f=exp_f
        )

        if operator in (">", ">=", "<", "<="):
            return self._eval_comparison(operator, ctx)
        if operator in ("==", "!="):
            return self._eval_equality(operator, ctx)
        if operator == "between":
            return self._eval_range(ctx)

        return (False, 0.0)

    @staticmethod
    def _eval_null_check(operator: str, actual: Any) -> tuple[bool, float]:
        """Evaluate is_null / not_null operators."""
        is_null = (
            actual is None or actual == "" or (isinstance(actual, float) and math.isnan(actual))
        )
        if operator == "is_null":
            return (is_null, 3.0 if is_null else 0.0)
        return (not is_null, 2.5 if not is_null else 0.0)

    @staticmethod
    def _eval_comparison(operator: str, ctx: _ConditionContext) -> tuple[bool, float]:
        """Evaluate >, >=, <, <= operators."""
        result = False
        sigma = 0.0
        if operator == ">":
            result = ctx.actual_val > ctx.exp_f
            if result and ctx.exp_f > 0:
                sigma = (ctx.actual_val - ctx.exp_f) / max(ctx.exp_f * 0.1, 1)
        elif operator == ">=":
            result = ctx.actual_val >= ctx.exp_f
            if result and ctx.exp_f > 0:
                sigma = (ctx.actual_val - ctx.exp_f) / max(ctx.exp_f * 0.1, 1)
        elif operator == "<":
            result = ctx.actual_val < ctx.exp_f
            if result and ctx.exp_f != 0:
                sigma = (ctx.exp_f - ctx.actual_val) / max(abs(ctx.exp_f) * 0.1, 1)
        elif operator == "<=":
            result = ctx.actual_val <= ctx.exp_f
            if result and ctx.exp_f != 0:
                sigma = (ctx.exp_f - ctx.actual_val) / max(abs(ctx.exp_f) * 0.1, 1)
        return (result, max(sigma, 0))

    @staticmethod
    def _eval_equality(operator: str, ctx: _ConditionContext) -> tuple[bool, float]:
        """Evaluate == / != operators."""
        if operator == "==":
            if isinstance(ctx.expected, bool):
                result = (
                    bool(ctx.actual_val) == ctx.expected
                    if ctx.actual_val is not None
                    else ctx.actual == ctx.expected
                )
            else:
                result = abs(ctx.actual_val - ctx.exp_f) < 0.001
            return (result, 3.0 if result else 0.0)
        # !=
        result = abs(ctx.actual_val - ctx.exp_f) >= 0.001
        return (result, 3.0 if result else 0.0)

    @staticmethod
    def _eval_range(ctx: _ConditionContext) -> tuple[bool, float]:
        """Evaluate between operator."""
        if isinstance(ctx.expected, (list, tuple)) and len(ctx.expected) == 2:
            lo, hi = float(ctx.expected[0]), float(ctx.expected[1])
            result = lo <= ctx.actual_val <= hi
            if result:
                center = (lo + hi) / 2
                half_range = (hi - lo) / 2
                sigma = abs(ctx.actual_val - center) / max(half_range * 0.3, 1)
                return (True, max(sigma, 0))
        return (False, 0.0)


def _safe_float(value: Any) -> float | None:
    """Safely convert a value to float."""
    if value is None or value == "":
        return None
    try:
        f = float(value)
        return None if math.isnan(f) else f
    except (ValueError, TypeError):
        return None

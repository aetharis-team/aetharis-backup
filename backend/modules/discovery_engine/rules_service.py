"""Rules evaluation service for the Discovery Engine.

Stateless service that evaluates astronomical sources against configurable
discovery rules to identify Points of Interest (POIs).

Ported from App-RefactorV3/src/services/discovery/rules_engine.py with
singleton removed (FastAPI Depends instead).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from backend.modules.discovery_engine.rule_evaluator import RuleEvaluator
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


# -- Rules Service -----------------------------------------------------------


class RulesService:
    """Stateless rules evaluation engine."""

    def __init__(
        self,
        rules: list[DiscoveryRule] | None = None,
        formulas: FormulaProvider | None = None,
        evaluator: RuleEvaluator | None = None,
    ) -> None:
        self.rules = rules if rules is not None else get_preset_rules(formulas)
        self._evaluator = evaluator or RuleEvaluator()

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
        enriched = self._evaluator.enrich_source(source, anomalies)

        for rule in self.get_enabled_rules():
            matched, sigma = self._evaluator.evaluate_rule(rule, enriched)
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

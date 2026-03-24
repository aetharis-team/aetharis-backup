"""Rule evaluation logic for the Discovery Engine.

Stateless evaluator that checks astronomical sources against rule conditions.
Extracted from RulesService to separate evaluation from CRUD/orchestration.
All functions are stateless (no I/O, no DB, no cache).
"""

from __future__ import annotations

import logging
import math
from typing import TYPE_CHECKING, Any, NamedTuple

if TYPE_CHECKING:
    from backend.modules.discovery_engine.rule_types import DiscoveryRule, RuleCondition

logger = logging.getLogger(__name__)


class _ConditionContext(NamedTuple):
    """Parsed values shared across condition evaluators."""

    actual: Any
    actual_val: float
    expected: Any
    exp_f: float


def _safe_float(value: Any) -> float | None:
    """Safely convert a value to float."""
    if value is None or value == "":
        return None
    try:
        f = float(value)
        return None if math.isnan(f) else f
    except (ValueError, TypeError):
        return None


def _compute_comparison_sigma(ctx: _ConditionContext, is_gt_direction: bool) -> float:
    """Compute sigma for a comparison operator result.

    For > / >= the numerator is actual - expected (requires exp_f > 0).
    For < / <= the numerator is expected - actual (requires exp_f != 0).
    """
    if is_gt_direction:
        if ctx.exp_f <= 0:
            return 0.0
        return (ctx.actual_val - ctx.exp_f) / max(ctx.exp_f * 0.1, 1)
    if ctx.exp_f == 0:
        return 0.0
    return (ctx.exp_f - ctx.actual_val) / max(abs(ctx.exp_f) * 0.1, 1)


class RuleEvaluator:
    """Stateless rule evaluation engine."""

    def enrich_source(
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

    def evaluate_rule(self, rule: DiscoveryRule, source: dict[str, Any]) -> tuple[bool, float]:
        """Evaluate a rule (AND logic on all conditions). Returns (matched, max_sigma)."""
        max_sigma = 0.0

        for condition in rule.conditions:
            result, sigma = self.evaluate_condition(condition, source)
            if not result:
                return (False, 0.0)
            max_sigma = max(max_sigma, sigma)

        return (True, max_sigma)

    def evaluate_condition(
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

        if isinstance(expected, (int, float)) and not isinstance(expected, bool):
            exp_f = float(expected)
        elif isinstance(expected, str):
            exp_f = _safe_float(expected) or 0.0
        else:
            exp_f = 0.0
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
        """Evaluate >, >=, <, <= operators via dispatch table."""
        _OPS: dict[str, tuple[bool, bool]] = {
            ">": (ctx.actual_val > ctx.exp_f, True),
            ">=": (ctx.actual_val >= ctx.exp_f, True),
            "<": (ctx.actual_val < ctx.exp_f, False),
            "<=": (ctx.actual_val <= ctx.exp_f, False),
        }
        entry = _OPS.get(operator)
        if entry is None:
            return (False, 0.0)
        result, is_gt_direction = entry
        sigma = 0.0
        if result:
            sigma = _compute_comparison_sigma(ctx, is_gt_direction)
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
        if isinstance(ctx.expected, bool):
            result = (
                bool(ctx.actual_val) != ctx.expected
                if ctx.actual_val is not None
                else ctx.actual != ctx.expected
            )
            return (result, 3.0 if result else 0.0)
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

"""Internal helpers shared across risk sub-modules.

Small utility functions: coefficient lookup, safe casting, risk-level mapping.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from backend.shared.formula_provider import FormulaProvider


def _fc(formulas: FormulaProvider | None, key: str, param: str, default: Any) -> Any:
    """Get coefficient from FormulaProvider or return default."""
    if formulas is not None:
        return formulas.get_coefficient(key, param, default)
    return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to float, handling None/NaN/inf."""
    if value is None:
        return default
    try:
        f = float(value)
        return default if math.isnan(f) or math.isinf(f) else f
    except (ValueError, TypeError):
        return default


def get_risk_level(score: float, formulas: FormulaProvider | None = None) -> str:
    """Determine risk level from score."""
    k = "launch_risk.risk_level_thresholds"
    low = _fc(formulas, k, "low", 20)
    medium = _fc(formulas, k, "medium", 40)
    high = _fc(formulas, k, "high", 60)
    if score < low:
        return "Low"
    if score < medium:
        return "Medium"
    if score < high:
        return "High"
    return "Critical"

"""Risk scoring, recommendations, and optimal launch windows.

Contains the main orchestrator (assess_launch_risk) and all supporting
functions for factor calculation, threshold recommendations, and window
generation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from backend.modules.launch_risk._helpers import _fc, get_risk_level
from backend.modules.launch_risk.density import calculate_orbital_density
from backend.modules.launch_risk.schemas import DensityAnalysisSchema, OptimalWindowSchema
from backend.modules.launch_risk.trajectory import calculate_collision_probability

if TYPE_CHECKING:
    from backend.shared.formula_provider import FormulaProvider


# -- Internal dataclass -------------------------------------------------------


@dataclass
class RiskFactors:
    """Breakdown of risk factors (each 0-max_points)."""

    debris_density: float = 0.0  # 0-25
    collision_probability: float = 0.0  # 0-30
    conjunction_events: float = 0.0  # 0-20
    orbital_congestion: float = 0.0  # 0-15
    temporal: float = 0.0  # 0-10

    @property
    def total(self) -> float:
        return (
            self.debris_density
            + self.collision_probability
            + self.conjunction_events
            + self.orbital_congestion
            + self.temporal
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "debris_density": round(self.debris_density, 1),
            "collision_probability": round(self.collision_probability, 1),
            "conjunction_events": round(self.conjunction_events, 1),
            "orbital_congestion": round(self.orbital_congestion, 1),
            "temporal": round(self.temporal, 1),
            "total": round(self.total, 1),
        }


# -- Risk factors -------------------------------------------------------------


def calculate_risk_factors(
    density_analysis: DensityAnalysisSchema,
    collision_prob: float,
    close_approaches: list[dict[str, Any]],
    launch_hour: int,
    formulas: FormulaProvider | None = None,
) -> RiskFactors:
    """Calculate the 5 risk factors with log-scale Pc scoring."""
    factors = RiskFactors()

    # 1. Debris density (0-25)
    density = density_analysis.density_per_1000km3
    dd_k = _fc(formulas, "launch_risk.debris_density_scale", "k", 10000)
    dd_max = _fc(formulas, "launch_risk.debris_density_scale", "max_score", 25)
    factors.debris_density = min(density * dd_k, dd_max)

    # 2. Collision probability (0-30) -- LOG SCALE (NASA CARA correction)
    cp_k = _fc(formulas, "launch_risk.collision_prob_scale_log", "k", 3)
    cp_floor = _fc(formulas, "launch_risk.collision_prob_scale_log", "floor", 1e-10)
    cp_floor = max(cp_floor, 1e-20)
    cp_max = _fc(formulas, "launch_risk.collision_prob_scale_log", "max_score", 30)
    clamped_prob = max(collision_prob, cp_floor)
    log_val = math.log10(clamped_prob)
    factors.collision_probability = min(max(0, cp_max + log_val * cp_k), cp_max)

    # 3. Conjunction events (0-20)
    ce_k = _fc(formulas, "launch_risk.conjunction_events_scale", "k", 2)
    ce_max = _fc(formulas, "launch_risk.conjunction_events_scale", "max_score", 20)
    factors.conjunction_events = min(len(close_approaches) * ce_k, ce_max)

    # 4. Orbital congestion (0-15)
    oc_div = _fc(formulas, "launch_risk.orbital_congestion_scale", "divisor", 10)
    oc_div = max(oc_div, 1)
    oc_max = _fc(formulas, "launch_risk.orbital_congestion_scale", "max_score", 15)
    total_objects = density_analysis.total_objects
    factors.orbital_congestion = min(total_objects / oc_div, oc_max)

    # 5. Temporal factor (0-10) -- heuristic
    t_day = _fc(formulas, "launch_risk.temporal_factor", "day", 6)
    t_night = _fc(formulas, "launch_risk.temporal_factor", "night", 3)
    t_start = _fc(formulas, "launch_risk.temporal_factor", "start", 6)
    t_end = _fc(formulas, "launch_risk.temporal_factor", "end", 18)
    if t_start <= t_end:
        in_day_range = t_start <= launch_hour < t_end
    else:
        in_day_range = launch_hour >= t_start or launch_hour < t_end
    factors.temporal = t_day if in_day_range else t_night

    return factors


# -- Recommendations ---------------------------------------------------------


def _debris_rec(rf: RiskFactors) -> dict[str, Any]:
    """Altitude adjustment recommendation for high debris density."""
    return {
        "key": "altitudeAdjustment",
        "text": "Consider altitude adjustment to reduce debris exposure",
        "urgency": "warning",
        "type": "avoidance",
        "delta_v_ms": round(rf.debris_density * 0.15, 1),
        "timing": "T-2h",
    }


def _conjunction_rec(approaches: list[dict[str, Any]]) -> dict[str, Any]:
    """Monitoring recommendation for excessive close approaches."""
    return {
        "key": "monitorObjects",
        "text": f"Monitor {len(approaches)} tracked objects with close approach potential",
        "urgency": "caution",
        "type": "monitoring",
        "count": len(approaches),
    }


def _collision_rec(rf: RiskFactors) -> dict[str, Any]:
    """Conjunction assessment recommendation for high collision probability."""
    return {
        "key": "conjunctionAssessment",
        "text": "Recommend detailed conjunction assessment with 18 SDS data",
        "urgency": "warning",
        "type": "assessment",
        "delta_v_ms": round(rf.collision_probability * 0.05, 1),
        "timing": "T-4h",
    }


def _high_debris_rec(density_analysis: DensityAnalysisSchema) -> dict[str, Any]:
    """Avoidance recommendation for high debris population."""
    debris_count = density_analysis.debris_count
    return {
        "key": "highDebris",
        "text": "High debris population in target orbit - consider collision avoidance maneuver capability",
        "urgency": "critical",
        "type": "avoidance",
        "delta_v_ms": round(min(debris_count * 0.02, 5.0), 1),
        "timing": "T-30min",
    }


def check_threshold_recommendations(
    risk_factors: RiskFactors,
    density_analysis: DensityAnalysisSchema,
    close_approaches: list[dict[str, Any]],
    formulas: FormulaProvider | None,
) -> list[dict[str, Any]]:
    """Check factor thresholds and emit specific recommendations."""
    recs: list[dict[str, Any]] = []
    rk = "launch_risk.rec_thresholds"
    debris_t = _fc(formulas, rk, "debris", 15)
    conj_t = _fc(formulas, rk, "conj", 5)
    coll_t = _fc(formulas, rk, "coll", 10)
    count_t = _fc(formulas, rk, "count", 50)

    if risk_factors.debris_density > debris_t:
        recs.append(_debris_rec(risk_factors))
    if len(close_approaches) > conj_t:
        recs.append(_conjunction_rec(close_approaches))
    if risk_factors.collision_probability > coll_t:
        recs.append(_collision_rec(risk_factors))
    if density_analysis.debris_count > count_t:
        recs.append(_high_debris_rec(density_analysis))

    return recs


def get_risk_level_recommendation(
    overall_score: float,
    formulas: FormulaProvider | None,
) -> dict[str, Any]:
    """Return a single recommendation based on overall risk level."""
    rlk = "launch_risk.risk_level_thresholds"
    low_t = _fc(formulas, rlk, "low", 20)
    med_t = _fc(formulas, rlk, "medium", 40)
    high_t = _fc(formulas, rlk, "high", 60)

    if overall_score < low_t:
        return {
            "key": "nominal",
            "text": "Launch conditions nominal - proceed with standard protocols",
            "urgency": "nominal",
            "type": "general",
        }
    if overall_score < med_t:
        return {
            "key": "elevatedAwareness",
            "text": "Elevated awareness recommended - monitor conjunction warnings",
            "urgency": "caution",
            "type": "monitoring",
        }
    if overall_score < high_t:
        return {
            "key": "windowOptimization",
            "text": "Consider launch window optimization to reduce risk",
            "urgency": "warning",
            "type": "avoidance",
            "timing": "T-6h",
        }
    return {
        "key": "highRisk",
        "text": "High risk conditions - recommend launch delay for detailed analysis",
        "urgency": "critical",
        "type": "assessment",
    }


def generate_recommendations(
    risk_factors: RiskFactors,
    density_analysis: DensityAnalysisSchema,
    close_approaches: list[dict[str, Any]],
    overall_score: float,
    formulas: FormulaProvider | None = None,
) -> list[dict[str, Any]]:
    """Generate structured safety recommendations based on analysis."""
    recommendations = check_threshold_recommendations(
        risk_factors, density_analysis, close_approaches, formulas
    )
    recommendations.append(get_risk_level_recommendation(overall_score, formulas))
    return recommendations


# -- Optimal windows ----------------------------------------------------------


def generate_optimal_windows(
    base_hour: int,
    overall_risk: float,
    hours_ahead: int = 72,
    interval_hours: int = 4,
    formulas: FormulaProvider | None = None,
) -> list[OptimalWindowSchema]:
    """Generate suggested launch windows over 72h."""
    base_dt = datetime.now(UTC).replace(hour=base_hour, minute=0, second=0, microsecond=0)
    num_windows = hours_ahead // interval_hours
    raw_windows: list[dict[str, Any]] = []

    for i in range(num_windows):
        window_dt = base_dt + timedelta(hours=i * interval_hours)
        window_hour = window_dt.hour
        day_offset = i * interval_hours // 24

        hour_factor = 1.1 if 6 <= window_hour <= 18 else 0.9
        day_factor = 1.0 + (day_offset * 0.02)
        variation = 0.15 * math.sin(i * 0.5)
        window_risk = max(0, min(overall_risk * hour_factor * day_factor * (1 + variation), 100))

        rec = categorize_window_risk(window_risk, overall_risk)
        label = format_day_label(day_offset)

        raw_windows.append(
            {
                "window_datetime": window_dt.isoformat(),
                "window_hour_utc": window_hour,
                "day_offset": day_offset,
                "day_label": label,
                "hours_from_now": i * interval_hours,
                "risk_score": round(window_risk, 1),
                "risk_level": get_risk_level(window_risk, formulas=formulas),
                "recommendation": rec,
            }
        )

    raw_windows.sort(key=lambda x: x["risk_score"])
    for i, window in enumerate(raw_windows):
        window["is_best"] = i < 3
        window["rank"] = i + 1 if i < 3 else None

    return [OptimalWindowSchema(**w) for w in raw_windows]


def categorize_window_risk(window_risk: float, overall_risk: float) -> str:
    """Categorize a window's risk relative to overall risk."""
    if overall_risk < 1e-9:
        return "optimal"
    if window_risk < overall_risk * 0.85:
        return "optimal"
    if window_risk < overall_risk:
        return "preferred"
    if window_risk < overall_risk * 1.15:
        return "acceptable"
    return "elevated"


def format_day_label(day_offset: int) -> str:
    """Human-readable label for a day offset."""
    if day_offset == 0:
        return "Today"
    if day_offset == 1:
        return "Tomorrow"
    return f"Day {day_offset + 1}"


# -- Main orchestrator --------------------------------------------------------


def assess_launch_risk(
    launch_site: dict[str, Any],
    target_orbit: dict[str, Any],
    launch_datetime: datetime,
    space_objects: list[dict[str, Any]],
    formulas: FormulaProvider | None = None,
) -> dict[str, Any]:
    """Perform comprehensive launch risk assessment."""
    from backend.modules.launch_risk.config import ALTITUDE_MARGIN_KM

    alt_min = target_orbit.get("alt_min", 350)
    alt_max = target_orbit.get("alt_max", 450)

    density_analysis = calculate_orbital_density(
        space_objects, alt_min, alt_max, margin_km=ALTITUDE_MARGIN_KM
    )

    threshold = _fc(formulas, "launch_risk.conjunction_threshold_km", "threshold", 20.0)
    collision_prob, close_approaches = calculate_collision_probability(
        launch_site, target_orbit, space_objects, threshold_km=threshold
    )

    # Normalize to UTC -- temporal thresholds are UTC-based
    utc_dt = launch_datetime.astimezone(UTC) if launch_datetime.tzinfo else launch_datetime
    launch_hour = utc_dt.hour
    risk_factors = calculate_risk_factors(
        density_analysis,
        collision_prob,
        close_approaches,
        launch_hour,
        formulas=formulas,
    )

    overall_risk = min(max(risk_factors.total, 0), 100)
    risk_level = get_risk_level(overall_risk, formulas=formulas)

    base_success = 100 - overall_risk
    sp_factor = _fc(formulas, "launch_risk.success_probability_cap", "factor", 0.98)
    sp_cap = _fc(formulas, "launch_risk.success_probability_cap", "cap", 99.5)
    sp_floor = _fc(formulas, "launch_risk.success_probability_cap", "floor", 50)
    success_probability = max(min(base_success * sp_factor, sp_cap), sp_floor)
    success_probability = max(min(success_probability, 100.0), 0.0)

    recommendations = generate_recommendations(
        risk_factors,
        density_analysis,
        close_approaches,
        overall_risk,
        formulas=formulas,
    )

    optimal_windows = generate_optimal_windows(
        launch_hour, overall_risk, hours_ahead=72, interval_hours=4, formulas=formulas
    )

    return {
        "overall_risk_score": round(overall_risk, 1),
        "risk_level": risk_level,
        "success_probability": round(success_probability, 1),
        "collision_probability": round(collision_prob, 8),
        "conjunction_events": len(close_approaches),
        "risk_factors": risk_factors.to_dict(),
        "high_risk_objects": close_approaches[:10],
        "recommendations": recommendations,
        "optimal_windows": [w.model_dump() for w in optimal_windows],
        "density_analysis": density_analysis.model_dump(),
    }

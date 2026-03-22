"""Pure risk calculation functions -- 5-factor model, trajectory, collision, recommendations.

Extracted from RiskService (F-329, F-331).
All functions are stateless (no I/O, no DB, no cache).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import numpy as np

from backend.modules.launch_risk.schemas import DensityAnalysisSchema, OptimalWindowSchema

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


# -- Helpers ------------------------------------------------------------------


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


# -- Risk level ---------------------------------------------------------------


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


# -- Orbital density ----------------------------------------------------------


def _empty_density_result() -> DensityAnalysisSchema:
    """Return a DensityAnalysisSchema for the empty/unavailable case."""
    return DensityAnalysisSchema(
        total_objects=0,
        debris_count=0,
        satellite_count=0,
        rocket_body_count=0,
        density_per_1000km3=0,
        risk_level="unknown",
        data_available=False,
    )


def _classify_density_risk(density: float) -> str:
    """Classify orbital density into a risk level."""
    if density < 0.001:
        return "low"
    if density < 0.01:
        return "moderate"
    if density < 0.1:
        return "elevated"
    return "high"


def _count_object_types(objects: list[dict[str, Any]]) -> tuple[int, int, int]:
    """Count (debris, rocket_body, payload) in an object list."""
    debris = sum(1 for o in objects if o.get("object_type") == "DEBRIS")
    rocket = sum(1 for o in objects if o.get("object_type") == "ROCKET BODY")
    payload = sum(1 for o in objects if o.get("object_type") == "PAYLOAD")
    return debris, rocket, payload


def calculate_orbital_density(
    objects: list[dict[str, Any]],
    alt_min: float,
    alt_max: float,
    *,
    margin_km: float = 0,
) -> DensityAnalysisSchema:
    """Calculate debris/satellite density in the observation shell.

    When ``margin_km`` > 0 the shell volume is computed for
    ``[alt_min - margin_km, alt_max + margin_km]`` so it matches the altitude
    band used to filter the objects (see ``ALTITUDE_MARGIN_KM``).
    """
    if not objects:
        return _empty_density_result()

    debris_count, rocket_count, payload_count = _count_object_types(objects)

    eff_min = alt_min - margin_km
    eff_max = alt_max + margin_km
    r_inner = 6371 + eff_min
    r_outer = 6371 + eff_max
    volume = (4 / 3) * math.pi * (r_outer**3 - r_inner**3)

    density = (len(objects) / volume) * 1000 if volume > 0 else 0

    return DensityAnalysisSchema(
        total_objects=len(objects),
        debris_count=debris_count,
        rocket_body_count=rocket_count,
        satellite_count=payload_count,
        altitude_band=f"{eff_min}-{eff_max} km",
        shell_volume_km3=round(volume, 0),
        density_per_1000km3=round(density, 6),
        risk_level=_classify_density_risk(density),
        data_available=True,
    )


# -- Trajectory ---------------------------------------------------------------


def generate_trajectory_points(
    launch_site: dict[str, Any],
    target_orbit: dict[str, Any],
    num_points: int = 30,
) -> list[dict[str, Any]]:
    """Generate simplified launch ascent trajectory points."""
    lat = launch_site.get("lat", 0)
    lon = launch_site.get("lon", 0)
    target_alt = (target_orbit.get("alt_min", 400) + target_orbit.get("alt_max", 450)) / 2
    inc = target_orbit.get("typical_inc", 51.6)

    # Launch azimuth from inclination geometry
    cos_lat = math.cos(math.radians(lat))
    if inc > abs(lat) and abs(cos_lat) > 0.001:
        cos_inc = math.cos(math.radians(inc))
        asin_arg = max(-1, min(1, cos_inc / cos_lat))
        launch_azimuth = 90 - math.degrees(math.asin(asin_arg))
    else:
        launch_azimuth = 90

    if num_points < 2:
        return [{"phase": "ascent", "time_seconds": 0, "lat": lat, "lon": lon, "alt_km": 0}]

    trajectory: list[dict[str, Any]] = []
    for i in range(num_points):
        t = i / (num_points - 1)

        # Exponential altitude profile
        alt = target_alt * (1 - math.exp(-3 * t))

        # Downrange distance
        downrange = t * 500

        delta_lat = (downrange / 111) * math.cos(math.radians(launch_azimuth))
        cos_lat_local = math.cos(math.radians(lat))
        if abs(cos_lat_local) < 0.01:
            delta_lon = 0.0
        else:
            delta_lon = (downrange / 111) * math.sin(math.radians(launch_azimuth)) / cos_lat_local

        trajectory.append(
            {
                "phase": "ascent",
                "time_seconds": int(t * 600),
                "lat": lat + delta_lat,
                "lon": lon + delta_lon,
                "alt_km": alt,
            }
        )

    return trajectory


# -- Collision probability ----------------------------------------------------


def calculate_keplerian_conjunction(
    trajectory: list[dict[str, Any]],
    valid_objects: list[dict[str, Any]],
    obj_lats: np.ndarray,
    obj_lons: np.ndarray,
    obj_alts: np.ndarray,
    threshold_km: float,
) -> list[dict[str, Any]]:
    """Vectorized Keplerian conjunction scan along a trajectory."""
    close_approaches: list[dict[str, Any]] = []
    for pt in trajectory:
        lat_diffs = np.abs(obj_lats - pt["lat"]) * 111
        lon_diffs = np.abs(obj_lons - pt["lon"]) * 111 * np.cos(np.radians(pt["lat"]))
        alt_diffs = np.abs(obj_alts - pt["alt_km"])
        distances = np.sqrt(lat_diffs**2 + lon_diffs**2 + alt_diffs**2)

        close_idx = np.where(distances < threshold_km)[0]
        for idx in close_idx:
            dist_km = _safe_float(distances[idx])
            risk_level = "critical" if dist_km < 1 else "high" if dist_km < 5 else "moderate"
            close_approaches.append(
                {
                    "name": valid_objects[idx].get("name", "Unknown"),
                    "object_type": valid_objects[idx].get("object_type", "Unknown"),
                    "norad_id": valid_objects[idx].get("norad_id", 0),
                    "distance_km": round(dist_km, 2),
                    "object_alt_km": round(_safe_float(valid_objects[idx].get("alt_km")), 0),
                    "trajectory_alt_km": round(_safe_float(pt["alt_km"]), 0),
                    "risk_level": risk_level,
                }
            )
    return close_approaches


def _filter_valid_objects(space_objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter objects that have valid lat/lon/alt_km coordinates."""
    return [
        obj
        for obj in space_objects
        if obj.get("lat") is not None
        and obj.get("lon") is not None
        and obj.get("alt_km") is not None
    ]


def _dedup_by_norad(close_approaches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate close approaches by NORAD ID, keeping the closest."""
    close_approaches.sort(key=lambda x: x["distance_km"])
    seen: set[int] = set()
    unique: list[dict[str, Any]] = []
    for ca in close_approaches:
        if ca["norad_id"] not in seen:
            seen.add(ca["norad_id"])
            unique.append(ca)
    return unique


def _approaches_to_probability(unique: list[dict[str, Any]]) -> float:
    """Convert deduplicated close approaches to a collision probability."""
    if not unique:
        return 1e-8
    risk_sum = sum(1 / (max(ca["distance_km"], 0.1) + 0.1) for ca in unique)
    return float(min(risk_sum * 0.1, 99.9))


def calculate_collision_probability(
    launch_site: dict[str, Any],
    target_orbit: dict[str, Any],
    space_objects: list[dict[str, Any]],
    threshold_km: float = 20.0,
) -> tuple[float, list[dict[str, Any]]]:
    """Calculate collision probability during launch ascent (vectorized)."""
    if not space_objects:
        return 1e-8, []

    valid = _filter_valid_objects(space_objects)
    if not valid:
        return 1e-8, []

    obj_lats = np.array([o["lat"] for o in valid])
    obj_lons = np.array([o["lon"] for o in valid])
    obj_alts = np.array([o["alt_km"] for o in valid])

    trajectory = generate_trajectory_points(launch_site, target_orbit)
    close_approaches = calculate_keplerian_conjunction(
        trajectory, valid, obj_lats, obj_lons, obj_alts, threshold_km
    )

    unique = _dedup_by_norad(close_approaches)
    prob = _approaches_to_probability(unique)

    return prob, unique[:20]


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


# -- Object type detection ----------------------------------------------------


def detect_object_type(name: str) -> str:
    """Heuristic type detection from satellite name."""
    upper = name.upper()
    if " DEB" in upper:
        return "DEBRIS"
    if " R/B" in upper:
        return "ROCKET BODY"
    return "PAYLOAD"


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

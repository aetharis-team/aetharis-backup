"""Formula definitions for Launch Risk assessment.

Documents all coefficients, thresholds, and constants used in the
5-factor risk model. Log-scale collision scoring aligns with NASA CARA.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FormulaDefinition:
    """A named formula with coefficients and metadata."""

    key: str
    name: str
    description: str
    expression: str
    coefficients: dict[str, Any] = field(default_factory=dict)
    validity_range: tuple[float, float] | None = None
    source: str = ""


FORMULAS: list[FormulaDefinition] = [
    FormulaDefinition(
        key="launch_risk.debris_density_scale",
        name="Debris density risk scaling",
        description="Converts density (objects/1000km^3) to 0-25 risk score",
        expression="min(density * k, max)",
        coefficients={"k": 2500, "max": 25},
    ),
    FormulaDefinition(
        key="launch_risk.collision_prob_scale_log",
        name="Collision probability log scaling (NASA CARA)",
        description="Log-scale Pc scoring: higher probability -> higher score. "
        "Replaces linear scaling from RefactorV3. Aligned with NASA CARA "
        "thresholds (1e-7 = attention, 1e-4 = maneuver required).",
        expression="min(max(0, 30 + log10(max(prob, floor)) * 3), max)",
        coefficients={"k": 3, "floor": 1e-10, "max": 30},
        source="NASA Conjunction Assessment Risk Analysis (CARA) thresholds",
    ),
    FormulaDefinition(
        key="launch_risk.conjunction_events_scale",
        name="Conjunction events risk scaling",
        description="Converts close approach count to 0-20 risk score",
        expression="min(count * k, max)",
        coefficients={"k": 2, "max": 20},
    ),
    FormulaDefinition(
        key="launch_risk.orbital_congestion_scale",
        name="Orbital congestion risk scaling",
        description="Converts total tracked objects to 0-15 risk score",
        expression="min(total_objects / divisor, max)",
        coefficients={"divisor": 10, "max": 15},
    ),
    FormulaDefinition(
        key="launch_risk.temporal_factor",
        name="Temporal risk heuristic",
        description="Day/night activity factor (6-18 UTC = peak). "
        "Heuristic without published reference; documents operational practice.",
        expression="day if start <= hour <= end else night",
        coefficients={"day": 6, "night": 3, "start": 6, "end": 18},
        source="Operational heuristic (no published reference)",
    ),
    FormulaDefinition(
        key="launch_risk.risk_level_thresholds",
        name="Risk level classification",
        description="Score thresholds for Low/Medium/High/Critical",
        expression="Low if score < low else Medium if score < medium else High if score < high else Critical",
        coefficients={"low": 20, "medium": 40, "high": 60},
    ),
    FormulaDefinition(
        key="launch_risk.success_probability_cap",
        name="Success probability calculation",
        description="Derives success probability from risk score with reliability factor",
        expression="max(min((100 - score) * factor, cap), 50)",
        coefficients={"cap": 99.5, "factor": 0.98},
    ),
    FormulaDefinition(
        key="launch_risk.conjunction_threshold_km",
        name="Conjunction distance threshold",
        description="Maximum distance (km) for close approach detection",
        expression="distance < threshold",
        coefficients={"threshold": 20.0},
    ),
    FormulaDefinition(
        key="launch_risk.trajectory_points",
        name="Trajectory discretization",
        description="Simplified ascent profile with exponential altitude model",
        expression="alt = target_alt * (1 - exp(-3*t)), downrange = t * downrange_km",
        coefficients={"num_points": 30, "downrange_km": 500, "ascent_time_s": 600},
    ),
    FormulaDefinition(
        key="launch_risk.density_risk_thresholds",
        name="Density risk classification",
        description="Density thresholds for orbital shell risk levels",
        expression="low if d < low else moderate if d < mod else elevated if d < elev else high",
        coefficients={"low": 0.001, "mod": 0.01, "elev": 0.1},
    ),
    FormulaDefinition(
        key="launch_risk.close_approach_risk",
        name="Close approach risk classification",
        description="Distance-based risk level for individual approaches",
        expression="critical if d < critical else high if d < high else moderate",
        coefficients={"critical": 1, "high": 5},
    ),
    FormulaDefinition(
        key="launch_risk.rec_thresholds",
        name="Recommendation triggers",
        description="Thresholds that activate specific safety recommendations",
        expression="conditional checks on factors/counts",
        coefficients={"debris": 15, "conj": 5, "coll": 10, "count": 50},
    ),
    FormulaDefinition(
        key="launch_risk.window_factors",
        name="Optimal window parameters",
        description="Risk variation factors for 72h launch window forecast",
        expression="risk * hour_factor * day_factor * (1 + amp * sin(i * 0.5))",
        coefficients={"day": 1.1, "night": 0.9, "offset": 0.02, "amp": 0.15},
    ),
    FormulaDefinition(
        key="launch_risk.earth_constants",
        name="Earth physical constants",
        description="WGS84 Earth radius and gravitational parameter",
        expression="R_earth, mu_earth",
        coefficients={"R": 6371.0, "mu": 398600.4418},
        source="WGS84",
    ),
    FormulaDefinition(
        key="launch_risk.lat_distance_km",
        name="Latitude/longitude to km conversion",
        description="Approximate degree-to-km conversion for distance calculations",
        expression="lat_km = lat_deg * 111, lon_km = lon_deg * 111 * cos(lat)",
        coefficients={"lat": 111, "lon_base": 111},
    ),
]

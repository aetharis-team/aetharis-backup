"""Orbital density analysis functions.

Computes debris/satellite density in spherical shells around target orbits.
"""

from __future__ import annotations

import math
from typing import Any

from backend.modules.launch_risk.schemas import DensityAnalysisSchema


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

    eff_min = max(alt_min - margin_km, 0)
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

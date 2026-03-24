"""Trajectory generation and collision probability functions.

Generates ascent trajectory points and computes vectorized conjunction scans.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from backend.modules.launch_risk._helpers import _safe_float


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

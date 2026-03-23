"""Orbital mechanics -- calculations, SGP4 propagation, CZML generation."""

from backend.shared.orbital.calculations import (
    EARTH_MU,
    EARTH_RADIUS_KM,
    MINUTES_PER_DAY,
    detect_object_type,
    get_altitude,
    get_orbit_info,
    get_orbital_period,
)
from backend.shared.orbital.czml import generate_czml, get_satellite_color
from backend.shared.orbital.czml_precomputer import CZMLPrecomputer
from backend.shared.orbital.propagator import (
    BatchPropagationResult,
    check_visibility,
    get_ground_track,
    propagate_batch,
    propagate_orbit,
    teme_to_geodetic_batch,
)

__all__ = [
    "EARTH_MU",
    "EARTH_RADIUS_KM",
    "MINUTES_PER_DAY",
    "BatchPropagationResult",
    "CZMLPrecomputer",
    "check_visibility",
    "detect_object_type",
    "generate_czml",
    "get_altitude",
    "get_ground_track",
    "get_orbit_info",
    "get_orbital_period",
    "get_satellite_color",
    "propagate_batch",
    "propagate_orbit",
    "teme_to_geodetic_batch",
]

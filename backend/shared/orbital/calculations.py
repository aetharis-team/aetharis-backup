"""Orbital mechanics calculations -- pure functions, no I/O."""

from __future__ import annotations

import logging
import math
from typing import Any

logger = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0
EARTH_MU = 398600.4418  # km^3/s^2, WGS84
MINUTES_PER_DAY = 1440.0


def get_altitude(omm_fields: dict[str, Any]) -> float | None:
    """Calculate approximate altitude from OMM mean motion.

    Assumes circular orbit. Uses Kepler's third law.
    """
    try:
        mean_motion = float(omm_fields["MEAN_MOTION"])

        if mean_motion <= 0:
            logger.warning("Invalid mean motion: %f", mean_motion)
            return None

        period_seconds = (MINUTES_PER_DAY / mean_motion) * 60.0
        semi_major_axis_km: float = (period_seconds**2 * EARTH_MU / (4.0 * math.pi**2)) ** (
            1.0 / 3.0
        )

        return semi_major_axis_km - EARTH_RADIUS_KM

    except (ValueError, KeyError, TypeError) as e:
        logger.debug("Failed to compute altitude from OMM: %s", e)
        return None


def get_orbital_period(omm_fields: dict[str, Any]) -> float | None:
    """Calculate orbital period in minutes from OMM mean motion."""
    try:
        mean_motion = float(omm_fields["MEAN_MOTION"])
        if mean_motion <= 0:
            return None
        return MINUTES_PER_DAY / mean_motion
    except (ValueError, KeyError, TypeError):
        return None


def get_orbit_info(omm_fields: dict[str, Any]) -> dict[str, Any]:
    """Extract orbital parameters from OMM data.

    Returns dict with inclination, eccentricity, period, altitude,
    orbit_type (LEO/MEO/GEO/HEO), RAAN, arg perigee, mean motion.
    On failure returns dict with 'error' key.
    """
    try:
        inclination = float(omm_fields["INCLINATION"])
        raan = float(omm_fields["RA_OF_ASC_NODE"])
        eccentricity = float(omm_fields["ECCENTRICITY"])
        arg_perigee = float(omm_fields["ARG_OF_PERICENTER"])
        mean_motion = float(omm_fields["MEAN_MOTION"])

        if mean_motion <= 0:
            return {"error": "Invalid mean motion"}

        period = MINUTES_PER_DAY / mean_motion

        semi_major_axis_km = ((period * 60.0 / (2.0 * math.pi)) ** 2 * EARTH_MU) ** (1.0 / 3.0)
        altitude_km = semi_major_axis_km - EARTH_RADIUS_KM

        if altitude_km < 2000:
            orbit_type = "LEO"
        elif 35786 - 500 < altitude_km < 35786 + 500:
            orbit_type = "GEO"
        elif altitude_km < 35786:
            orbit_type = "MEO"
        else:
            orbit_type = "HEO"

        return {
            "inclination_deg": round(inclination, 2),
            "eccentricity": round(eccentricity, 6),
            "period_minutes": round(period, 2),
            "mean_motion_rev_day": round(mean_motion, 4),
            "altitude_km_approx": round(altitude_km, 0),
            "orbit_type": orbit_type,
            "raan_deg": round(raan, 2),
            "arg_perigee_deg": round(arg_perigee, 2),
        }

    except (ValueError, KeyError, TypeError) as e:
        logger.warning("Failed to parse orbital info from OMM: %s", e)
        return {"error": str(e)}


# -- Object type detection ----------------------------------------------------


def detect_object_type(name: str) -> str:
    """Heuristic type detection from satellite name."""
    upper = name.upper()
    if " DEB" in upper:
        return "DEBRIS"
    if " R/B" in upper:
        return "ROCKET BODY"
    return "PAYLOAD"

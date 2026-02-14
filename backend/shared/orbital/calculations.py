"""Orbital mechanics calculations -- pure functions, no I/O."""

from __future__ import annotations

import logging
import math
from typing import Any

logger = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0
EARTH_MU = 398600.4418  # km^3/s^2, WGS84
MINUTES_PER_DAY = 1440.0


def get_altitude_from_tle(tle_line2: str) -> float | None:
    """Calculate approximate altitude from TLE line 2 mean motion.

    Assumes circular orbit. Uses Kepler's third law.
    """
    try:
        mean_motion = float(tle_line2[52:63].strip())

        if mean_motion <= 0:
            logger.warning("Invalid mean motion: %f", mean_motion)
            return None

        period_seconds = (MINUTES_PER_DAY / mean_motion) * 60.0
        semi_major_axis_km: float = (
            period_seconds**2 * EARTH_MU / (4.0 * math.pi**2)
        ) ** (1.0 / 3.0)

        return semi_major_axis_km - EARTH_RADIUS_KM

    except (ValueError, IndexError) as e:
        logger.debug("Failed to parse TLE line 2: %s", e)
        return None
    except Exception as e:
        logger.error("Unexpected error in get_altitude_from_tle: %s", e, exc_info=True)
        return None


def get_orbital_period(tle_line2: str) -> float | None:
    """Calculate orbital period in minutes from TLE line 2."""
    try:
        mean_motion = float(tle_line2[52:63].strip())
        if mean_motion <= 0:
            return None
        return MINUTES_PER_DAY / mean_motion
    except (ValueError, IndexError):
        return None


def get_orbit_info(tle_line1: str, tle_line2: str) -> dict[str, Any]:  # noqa: ARG001
    """Extract orbital parameters from TLE data.

    Returns dict with inclination, eccentricity, period, altitude,
    orbit_type (LEO/MEO/GEO/HEO), RAAN, arg perigee, mean motion.
    On failure returns dict with 'error' key.
    """
    try:
        if not tle_line2 or len(tle_line2) < 63:
            return {"error": "Invalid TLE line 2"}

        inclination = float(tle_line2[8:16].strip())
        raan = float(tle_line2[17:25].strip())
        eccentricity = float("0." + tle_line2[26:33].strip())
        arg_perigee = float(tle_line2[34:42].strip())
        float(tle_line2[43:51].strip())  # mean anomaly -- parsed for validation
        mean_motion = float(tle_line2[52:63].strip())

        if mean_motion <= 0:
            return {"error": "Invalid mean motion"}

        period = MINUTES_PER_DAY / mean_motion

        semi_major_axis_km = (
            (period * 60.0 / (2.0 * math.pi)) ** 2 * EARTH_MU
        ) ** (1.0 / 3.0)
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

    except (ValueError, IndexError) as e:
        logger.warning("Failed to parse orbital info from TLE: %s", e)
        return {"error": str(e)}

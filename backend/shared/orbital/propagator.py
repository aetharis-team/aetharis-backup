"""SGP4 orbit propagation with TEME->geodetic conversion via astropy."""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from astropy import units as u
from astropy.coordinates import ITRS, TEME, CartesianRepresentation, EarthLocation
from astropy.time import Time
from sgp4 import omm as sgp4_omm
from sgp4.api import WGS84, Satrec

logger = logging.getLogger(__name__)

DEFAULT_HOURS_AHEAD = 6
DEFAULT_STEP_MINUTES = 5


def _create_satrec(omm_fields: dict[str, Any]) -> Satrec:
    """Create a Satrec from OMM fields using WGS84 gravity model.

    Normalizes EPOCH format for sgp4.omm which requires '%Y-%m-%dT%H:%M:%S.%f'.
    """
    epoch = omm_fields.get("EPOCH", "")
    if epoch and "." not in epoch.rstrip("Z"):
        normalized = dict(omm_fields)
        normalized["EPOCH"] = epoch.replace("Z", "") + ".000000"
        omm_fields = normalized
    elif epoch.endswith("Z"):
        normalized = dict(omm_fields)
        normalized["EPOCH"] = epoch[:-1]
        omm_fields = normalized

    sat = Satrec()
    sgp4_omm.initialize(sat, omm_fields, WGS84)
    return sat


async def propagate_orbit(
    omm_fields: dict[str, Any],
    hours_ahead: int = DEFAULT_HOURS_AHEAD,
    step_minutes: int = DEFAULT_STEP_MINUTES,
) -> list[dict[str, Any]]:
    """Propagate satellite orbit using SGP4 from OMM orbital elements.

    Returns list of dicts with time, lat, lon, alt_km, velocity_km_s.
    """
    if hours_ahead < 0:
        raise ValueError(f"hours_ahead must be non-negative, got {hours_ahead}")
    if step_minutes <= 0:
        raise ValueError(f"step_minutes must be positive, got {step_minutes}")

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        _propagate_sync,
        omm_fields,
        hours_ahead,
        step_minutes,
    )


def _propagate_sync(
    omm_fields: dict[str, Any],
    hours_ahead: int,
    step_minutes: int,
) -> list[dict[str, Any]]:
    sat = _create_satrec(omm_fields)

    now = datetime.now(UTC)
    results: list[dict[str, Any]] = []
    current = now
    end = now + timedelta(hours=hours_ahead)

    while current <= end:
        jd, fr = datetime_to_jd(current)
        e, r, v = sat.sgp4(jd, fr)

        if e != 0:
            logger.warning("SGP4 error code %d at %s", e, current.isoformat())
            current += timedelta(minutes=step_minutes)
            continue

        lat, lon, alt_km = teme_to_geodetic(r, current)
        velocity_km_s = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)

        results.append(
            {
                "time": current.isoformat(),
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "alt_km": round(alt_km, 2),
                "velocity_km_s": round(velocity_km_s, 2),
            }
        )

        current += timedelta(minutes=step_minutes)

    return results


async def get_ground_track(
    omm_fields: dict[str, Any],
    hours: int = 2,
    step_minutes: int = 1,
) -> list[tuple[float, float]]:
    """Extract (lat, lon) tuples from propagation."""
    points = await propagate_orbit(omm_fields, hours, step_minutes)
    return [(p["lat"], p["lon"]) for p in points]


async def check_visibility(
    omm_fields: dict[str, Any],
    observer_lat: float,
    observer_lon: float,
    observer_alt_m: float = 0,
) -> dict[str, Any]:
    """Compute satellite visibility from an observer location."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        _check_visibility_sync,
        omm_fields,
        observer_lat,
        observer_lon,
        observer_alt_m,
    )


def _check_visibility_sync(
    omm_fields: dict[str, Any],
    observer_lat: float,
    observer_lon: float,
    observer_alt_m: float,
) -> dict[str, Any]:
    if observer_alt_m < 0:
        observer_alt_m = 0

    sat = _create_satrec(omm_fields)
    now = datetime.now(UTC)
    jd, fr = datetime_to_jd(now)
    e, r, _v = sat.sgp4(jd, fr)

    if e != 0:
        return {"error": f"SGP4 error code {e}"}

    # Satellite position in ITRS
    t = Time(now)
    teme_cart = CartesianRepresentation(r[0] * u.km, r[1] * u.km, r[2] * u.km)
    teme_coord = TEME(teme_cart, obstime=t)
    itrs_coord = teme_coord.transform_to(ITRS(obstime=t))

    # Observer position
    obs_loc = EarthLocation.from_geodetic(
        lon=observer_lon * u.deg,
        lat=observer_lat * u.deg,
        height=observer_alt_m * u.m,
    )

    # Topocentric: vector from observer to satellite in ITRS
    sat_xyz = itrs_coord.cartesian.xyz.to(u.m).value
    obs_xyz = obs_loc.geocentric
    obs_xyz_m = np.array(
        [obs_xyz[0].to(u.m).value, obs_xyz[1].to(u.m).value, obs_xyz[2].to(u.m).value]
    )
    diff = sat_xyz - obs_xyz_m

    # Distance
    distance_km = float(np.sqrt(np.sum(diff**2)) / 1000.0)

    # Compute alt/az using ENU frame
    obs_lat_r = math.radians(observer_lat)
    obs_lon_r = math.radians(observer_lon)

    # Rotation to ENU
    sin_lat = math.sin(obs_lat_r)
    cos_lat = math.cos(obs_lat_r)
    sin_lon = math.sin(obs_lon_r)
    cos_lon = math.cos(obs_lon_r)

    e_enu = -sin_lon * diff[0] + cos_lon * diff[1]
    n_enu = -sin_lat * cos_lon * diff[0] - sin_lat * sin_lon * diff[1] + cos_lat * diff[2]
    u_enu = cos_lat * cos_lon * diff[0] + cos_lat * sin_lon * diff[1] + sin_lat * diff[2]

    horiz_dist = math.sqrt(e_enu**2 + n_enu**2)
    alt_deg = math.degrees(math.atan2(u_enu, horiz_dist))
    az_deg = math.degrees(math.atan2(e_enu, n_enu)) % 360.0

    return {
        "altitude_deg": round(alt_deg, 2),
        "azimuth_deg": round(az_deg, 2),
        "distance_km": round(distance_km, 2),
        "is_visible": alt_deg > 0,
    }


def datetime_to_jd(dt: datetime) -> tuple[float, float]:
    """Convert datetime to Julian Date (jd, fraction) for sgp4."""
    jd_base = (
        367 * dt.year
        - int(7 * (dt.year + int((dt.month + 9) / 12)) / 4)
        + int(275 * dt.month / 9)
        + dt.day
        + 1721013.5
    )
    fr = (dt.hour + dt.minute / 60.0 + (dt.second + dt.microsecond / 1e6) / 3600.0) / 24.0
    return jd_base, fr


def teme_to_geodetic(
    r_teme_km: tuple[float, float, float],
    dt: datetime,
) -> tuple[float, float, float]:
    """Convert TEME position to geodetic (lat, lon, alt_km)."""
    t = Time(dt)
    teme_cart = CartesianRepresentation(
        r_teme_km[0] * u.km,
        r_teme_km[1] * u.km,
        r_teme_km[2] * u.km,
    )
    teme_coord = TEME(teme_cart, obstime=t)
    itrs_coord = teme_coord.transform_to(ITRS(obstime=t))

    loc = EarthLocation.from_geocentric(
        itrs_coord.cartesian.x,
        itrs_coord.cartesian.y,
        itrs_coord.cartesian.z,
    )

    lat = float(loc.lat.deg)
    lon = float(loc.lon.deg)
    alt_km = float(loc.height.to(u.km).value)

    return lat, lon, alt_km

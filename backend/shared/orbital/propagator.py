"""SGP4 orbit propagation with TEME->geodetic conversion via astropy."""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple

import numpy as np
from astropy import units as u
from astropy.coordinates import ITRS, TEME, CartesianRepresentation, EarthLocation
from astropy.time import Time
from sgp4 import omm as sgp4_omm
from sgp4.api import WGS84, Satrec, SatrecArray

logger = logging.getLogger(__name__)

DEFAULT_HOURS_AHEAD = 6
DEFAULT_STEP_MINUTES = 5

# WGS84 ellipsoid parameters
_WGS84_A = 6378.137  # semi-major axis (km)
_WGS84_F = 1.0 / 298.257223563  # flattening
_WGS84_E2 = 2 * _WGS84_F - _WGS84_F**2  # eccentricity squared


class BatchPropagationResult(NamedTuple):
    """Result of batch SGP4 propagation for multiple satellites."""

    lats: np.ndarray  # shape (n_sats, n_steps) -- degrees
    lons: np.ndarray  # shape (n_sats, n_steps) -- degrees
    alts_km: np.ndarray  # shape (n_sats, n_steps) -- km
    times_iso: list[str]  # length n_steps -- ISO 8601 strings
    valid_mask: np.ndarray  # shape (n_sats, n_steps) -- bool
    norad_ids: list[int]  # length n_sats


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


def teme_to_geodetic_batch(
    r_teme_km: np.ndarray,
    jds: np.ndarray,
    frs: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized TEME to geodetic conversion using direct WGS84 formulas.

    Args:
        r_teme_km: TEME positions in km. Shape (N, 3), (N_sats, N_steps, 3),
                   or any shape (..., 3).
        jds: Julian date integer parts. Shape must broadcast with r_teme_km[..., 0].
        frs: Julian date fractional parts. Same shape requirement as jds.

    Returns:
        Tuple of (lat_deg, lon_deg, alt_km) numpy arrays with shape r_teme_km.shape[:-1].
    """
    original_shape = r_teme_km.shape[:-1]

    x_teme = r_teme_km[..., 0]
    y_teme = r_teme_km[..., 1]
    z_teme = r_teme_km[..., 2]

    # GMST in radians from Julian date
    t_centuries = (jds + frs - 2451545.0) / 36525.0
    gmst_seconds = (
        67310.54841
        + (876600 * 3600 + 8640184.812866) * t_centuries
        + 0.093104 * t_centuries**2
        - 6.2e-6 * t_centuries**3
    )
    gmst_rad = np.deg2rad((gmst_seconds % 86400) / 240.0)

    # TEME -> ECEF rotation
    cos_g = np.cos(gmst_rad)
    sin_g = np.sin(gmst_rad)
    x_ecef = cos_g * x_teme + sin_g * y_teme
    y_ecef = -sin_g * x_teme + cos_g * y_teme
    z_ecef = z_teme

    # Geodetic from ECEF (iterative WGS84)
    lon_rad = np.arctan2(y_ecef, x_ecef)
    p = np.sqrt(x_ecef**2 + y_ecef**2)

    # Initial latitude guess
    lat_rad = np.arctan2(z_ecef, p * (1 - _WGS84_E2))

    # Iterate for convergence (4 iterations is sufficient for < 1mm accuracy)
    n_val = np.empty_like(lat_rad)
    for _ in range(4):
        sin_lat = np.sin(lat_rad)
        n_val = _WGS84_A / np.sqrt(1 - _WGS84_E2 * sin_lat**2)
        lat_rad = np.arctan2(z_ecef + _WGS84_E2 * n_val * sin_lat, p)

    # Altitude
    cos_lat = np.cos(lat_rad)
    # Avoid division by zero at poles
    with np.errstate(divide="ignore", invalid="ignore"):
        alt_km = np.where(
            np.abs(cos_lat) > 1e-10,
            p / cos_lat - n_val,
            np.abs(z_ecef) / np.abs(np.sin(lat_rad)) - n_val * (1 - _WGS84_E2),
        )

    lat_deg = np.rad2deg(lat_rad)
    lon_deg = np.rad2deg(lon_rad)

    assert lat_deg.shape == original_shape
    assert lon_deg.shape == original_shape
    assert alt_km.shape == original_shape

    return lat_deg, lon_deg, alt_km


def _build_time_grid(
    now: datetime,
    hours_ahead: int,
    step_minutes: int,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Build numpy arrays of Julian dates for propagation time grid.

    Returns:
        Tuple of (jds, frs, times_iso) where jds/frs are 1D numpy arrays
        and times_iso is a list of ISO 8601 strings.
    """
    n_steps = int(hours_ahead * 60 / step_minutes) + 1
    step_td = timedelta(minutes=step_minutes)

    jds_list: list[float] = []
    frs_list: list[float] = []
    times_iso: list[str] = []

    current = now
    for _ in range(n_steps):
        jd, fr = datetime_to_jd(current)
        jds_list.append(jd)
        frs_list.append(fr)
        times_iso.append(current.isoformat())
        current += step_td

    return np.array(jds_list), np.array(frs_list), times_iso


def propagate_batch(
    omm_list: list[dict[str, Any]],
    hours_ahead: int = DEFAULT_HOURS_AHEAD,
    step_minutes: int = DEFAULT_STEP_MINUTES,
) -> BatchPropagationResult:
    """Batch-propagate multiple satellites using SatrecArray (C++ vectorized).

    Uses SatrecArray for batch SGP4 propagation and teme_to_geodetic_batch
    for vectorized coordinate conversion. Satellites with SGP4 errors are
    marked in valid_mask but not removed.

    Args:
        omm_list: List of OMM field dicts (one per satellite).
        hours_ahead: Propagation duration in hours (default 6).
        step_minutes: Time step in minutes (default 5).

    Returns:
        BatchPropagationResult with numpy arrays for all satellites.
    """
    if hours_ahead < 0:
        raise ValueError(f"hours_ahead must be non-negative, got {hours_ahead}")
    if step_minutes <= 0:
        raise ValueError(f"step_minutes must be positive, got {step_minutes}")

    if not omm_list:
        empty = np.empty((0, 0))
        return BatchPropagationResult(
            lats=empty,
            lons=empty,
            alts_km=empty,
            times_iso=[],
            valid_mask=np.empty((0, 0), dtype=bool),
            norad_ids=[],
        )

    # Build satrecs and extract NORAD IDs
    satrecs: list[Satrec] = []
    norad_ids: list[int] = []
    for omm in omm_list:
        satrecs.append(_create_satrec(omm))
        norad_ids.append(int(omm.get("NORAD_CAT_ID", 0)))

    # Build time grid
    now = datetime.now(UTC)
    jds, frs, times_iso = _build_time_grid(now, hours_ahead, step_minutes)

    # Batch propagation with SatrecArray
    sat_array = SatrecArray(satrecs)
    e, r, _v = sat_array.sgp4(jds, frs)
    # e: (n_sats, n_steps), r: (n_sats, n_steps, 3)

    # Build valid mask (error code 0 = success)
    valid_mask = e == 0

    # Log warnings for failed satellites
    failed_sats = np.where(~np.all(valid_mask, axis=1))[0]
    for idx in failed_sats:
        n_errors = int(np.sum(~valid_mask[idx]))
        logger.warning(
            "SGP4 errors for NORAD %d: %d/%d steps failed",
            norad_ids[idx],
            n_errors,
            len(jds),
        )

    # Broadcast jds/frs to match r shape for teme_to_geodetic_batch
    # jds/frs are (n_steps,), need to broadcast to (n_sats, n_steps)
    jds_broadcast = np.broadcast_to(jds[np.newaxis, :], r.shape[:2])
    frs_broadcast = np.broadcast_to(frs[np.newaxis, :], r.shape[:2])

    # Vectorized coordinate conversion
    lats, lons, alts_km = teme_to_geodetic_batch(r, jds_broadcast, frs_broadcast)
    # lats, lons, alts_km: (n_sats, n_steps)

    # Zero out invalid points
    lats = np.where(valid_mask, lats, 0.0)
    lons = np.where(valid_mask, lons, 0.0)
    alts_km = np.where(valid_mask, alts_km, 0.0)

    return BatchPropagationResult(
        lats=lats,
        lons=lons,
        alts_km=alts_km,
        times_iso=times_iso,
        valid_mask=valid_mask,
        norad_ids=norad_ids,
    )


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
    jds, frs, times_iso = _build_time_grid(now, hours_ahead, step_minutes)

    # Vectorized single-satellite propagation
    e, r, v = sat.sgp4_array(jds, frs)
    # e: (n_steps,), r: (n_steps, 3), v: (n_steps, 3)

    # Vectorized coordinate conversion
    lats, lons, alts_km = teme_to_geodetic_batch(r, jds, frs)
    # lats, lons, alts_km: (n_steps,)

    # Compute velocity magnitudes
    velocities = np.sqrt(np.sum(v**2, axis=1))

    results: list[dict[str, Any]] = []
    for i in range(len(jds)):
        if e[i] != 0:
            logger.warning("SGP4 error code %d at %s", e[i], times_iso[i])
            continue

        results.append(
            {
                "time": times_iso[i],
                "lat": round(float(lats[i]), 4),
                "lon": round(float(lons[i]), 4),
                "alt_km": round(float(alts_km[i]), 2),
                "velocity_km_s": round(float(velocities[i]), 2),
            }
        )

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
    """Convert TEME position to geodetic (lat, lon, alt_km).

    Uses astropy for high-precision conversion. Kept for use by
    check_visibility and launch_risk which need per-point accuracy.
    """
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

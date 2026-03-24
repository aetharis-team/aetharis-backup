"""Standalone detector functions for anomaly detection.

Each function takes a DataFrame, optional sigma threshold, and a ``coeff_fn``
callable that mirrors ``AnomalyService._coeff(key, param, default)``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd

from backend.shared.anomaly.models import (
    Anomaly,
    AnomalyType,
    _safe_float,
    get_severity,
    safe_source_id,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    CoeffFn = Callable[[str, str, Any], Any]


# -- Photometric --------------------------------------------------------------


def detect_photometric_anomalies(
    df: pd.DataFrame, sigma_threshold: float, coeff_fn: CoeffFn
) -> list[Anomaly]:
    anomalies: list[Anomaly] = []

    for _, row in df.iterrows():
        sid = safe_source_id(row)
        gaia_g = _safe_float(row.get("phot_g_mean_mag"))
        bp_rp = _safe_float(row.get("bp_rp"))

        if gaia_g is not None:
            # Gaia/SDSS check (corrected EDR3 Table 5.6)
            sdss_g = _safe_float(row.get("sdss_g"))
            sdss_r = _safe_float(row.get("sdss_r"))
            if sdss_g is not None and sdss_r is not None and bp_rp is not None:
                a = _check_gaia_sdss(sid, gaia_g, bp_rp, sdss_g, sigma_threshold, coeff_fn)
                if a is not None:
                    anomalies.append(a)

            # Gaia/2MASS check (corrected EDR3 Table 5.7)
            k_mag = _safe_float(row.get("k_mag"))
            if k_mag is not None and bp_rp is not None:
                a = _check_gaia_2mass(sid, gaia_g, bp_rp, k_mag, sigma_threshold, coeff_fn)
                if a is not None:
                    anomalies.append(a)

    return anomalies


def _check_gaia_sdss(
    sid: str,
    gaia_g: float,
    bp_rp: float,
    sdss_g: float,
    sigma_threshold: float,
    coeff_fn: CoeffFn,
) -> Anomaly | None:
    """Gaia G vs SDSS g using corrected EDR3 polynomial (Table 5.6)."""
    k = "cosmic_queries.gaia_sdss_photometric"
    c0 = coeff_fn(k, "c0", 0.2199)
    c1 = coeff_fn(k, "c1", -0.6365)
    c2 = coeff_fn(k, "c2", -0.1548)
    c3 = coeff_fn(k, "c3", 0.0064)
    rms = coeff_fn(k, "rms", 0.0745)
    if rms == 0:
        return None
    expected_g = sdss_g + c0 + c1 * bp_rp + c2 * bp_rp**2 + c3 * bp_rp**3
    delta_mag = abs(gaia_g - expected_g)
    sigma = delta_mag / rms
    if sigma > sigma_threshold:
        return Anomaly(
            source_id=sid,
            anomaly_type=AnomalyType.PHOTOMETRIC,
            severity=get_severity(sigma),
            sigma=sigma,
            description=f"Gaia G vs SDSS g discrepancy: delta={delta_mag:.3f} mag ({sigma:.1f}sigma)",
            details={"delta_mag": round(delta_mag, 3), "expected_g": round(expected_g, 3)},
        )
    return None


def _check_gaia_2mass(
    sid: str,
    gaia_g: float,
    bp_rp: float,
    k_mag: float,
    sigma_threshold: float,
    coeff_fn: CoeffFn,
) -> Anomaly | None:
    """Gaia G-Ks vs BP-RP using corrected EDR3 polynomial (Table 5.7)."""
    k = "cosmic_queries.gaia_2mass_photometric"
    c0 = coeff_fn(k, "c0", -0.0981)
    c1 = coeff_fn(k, "c1", 2.089)
    c2 = coeff_fn(k, "c2", -0.1579)
    rms = coeff_fn(k, "rms", 0.0855)
    if rms == 0:
        return None
    g_k = gaia_g - k_mag
    expected_g_k = c0 + c1 * bp_rp + c2 * bp_rp**2
    delta = abs(g_k - expected_g_k)
    sigma = delta / rms
    if sigma > sigma_threshold:
        return Anomaly(
            source_id=sid,
            anomaly_type=AnomalyType.PHOTOMETRIC,
            severity=get_severity(sigma),
            sigma=sigma,
            description=f"Gaia G-Ks vs BP-RP discrepancy: delta={delta:.3f} mag ({sigma:.1f}sigma)",
            details={"delta_g_k": round(delta, 3), "expected_g_k": round(expected_g_k, 3)},
        )
    return None


# -- Astrometric --------------------------------------------------------------


def detect_astrometric_anomalies(
    df: pd.DataFrame,
    sigma_threshold: float,
) -> list[Anomaly]:
    anomalies: list[Anomaly] = []

    if "xmatch_dist_arcsec" not in df.columns:
        return anomalies

    dist_vals = pd.to_numeric(df.get("xmatch_dist_arcsec"), errors="coerce")
    sigma_vals = dist_vals / 0.3  # typical error ~0.3 arcsec

    mask = (dist_vals > 1.0) & (sigma_vals > sigma_threshold) & (~dist_vals.isna())

    for idx in df.index[mask]:
        row = df.loc[idx]
        sid = safe_source_id(row)
        dist = float(dist_vals.loc[idx])
        sigma = float(sigma_vals.loc[idx])
        anomalies.append(
            Anomaly(
                source_id=sid,
                anomaly_type=AnomalyType.ASTROMETRIC,
                severity=get_severity(sigma),
                sigma=sigma,
                description=f"Large positional offset: {dist:.2f} arcsec ({sigma:.1f}sigma)",
                details={"dist_arcsec": round(dist, 2)},
            )
        )

    return anomalies


# -- Color --------------------------------------------------------------------


def detect_color_anomalies(
    df: pd.DataFrame,
    sigma_threshold: float,
    coeff_fn: CoeffFn,
) -> list[Anomaly]:
    anomalies: list[Anomaly] = []

    if "bp_rp" not in df.columns:
        return anomalies

    ck = "cosmic_queries.color_range_limits"
    bp_rp_min = coeff_fn(ck, "bp_rp_min", -0.5)
    bp_rp_max = coeff_fn(ck, "bp_rp_max", 5.0)

    for _, row in df.iterrows():
        bp_rp = _safe_float(row.get("bp_rp"))
        if bp_rp is None:
            continue

        sid = safe_source_id(row)

        # Extreme blue (asymmetric threshold, BUG-36)
        if bp_rp < bp_rp_min:
            sigma = abs(bp_rp - bp_rp_min) / 0.3
            if sigma > sigma_threshold:
                anomalies.append(
                    Anomaly(
                        source_id=sid,
                        anomaly_type=AnomalyType.COLOR,
                        severity=get_severity(sigma),
                        sigma=sigma,
                        description=f"Extreme blue color: BP-RP={bp_rp:.2f} ({sigma:.1f}sigma)",
                        details={"bp_rp": round(bp_rp, 3)},
                    )
                )

        # Extreme red
        elif bp_rp > bp_rp_max:
            sigma = abs(bp_rp - bp_rp_max) / 0.5
            if sigma > sigma_threshold:
                anomalies.append(
                    Anomaly(
                        source_id=sid,
                        anomaly_type=AnomalyType.COLOR,
                        severity=get_severity(sigma),
                        sigma=sigma,
                        description=f"Extreme red color: BP-RP={bp_rp:.2f} ({sigma:.1f}sigma)",
                        details={"bp_rp": round(bp_rp, 3)},
                    )
                )

    return anomalies


# -- Missing crossmatch -------------------------------------------------------


def detect_missing_crossmatch(
    df: pd.DataFrame,
) -> list[Anomaly]:
    anomalies: list[Anomaly] = []

    for _, row in df.iterrows():
        sid = safe_source_id(row)
        g_mag = _safe_float(row.get("phot_g_mean_mag"))
        if g_mag is None:
            continue

        # Bright (G < 16) should have 2MASS
        if g_mag < 16:
            k_mag = _safe_float(row.get("k_mag"))
            if k_mag is None:
                anomalies.append(
                    Anomaly(
                        source_id=sid,
                        anomaly_type=AnomalyType.MISSING,
                        severity="medium",
                        sigma=3.0,
                        description=f"Bright source (G={g_mag:.1f}) missing 2MASS counterpart",
                        details={"g_mag": round(g_mag, 1)},
                    )
                )

        # G < 18 should have SDSS (in SDSS footprint)
        if g_mag < 18:
            sdss_g = _safe_float(row.get("sdss_g"))
            has_sdss_col = "sdss_g" in row.index if hasattr(row, "index") else "sdss_g" in row
            if sdss_g is None and has_sdss_col:
                anomalies.append(
                    Anomaly(
                        source_id=sid,
                        anomaly_type=AnomalyType.MISSING,
                        severity="low",
                        sigma=2.0,
                        description=f"Source (G={g_mag:.1f}) missing SDSS counterpart",
                        details={"g_mag": round(g_mag, 1)},
                    )
                )

    return anomalies

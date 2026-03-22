"""Pure SED (Spectral Energy Distribution) computation functions.

Stateless (no I/O, no DB, no cache).
"""

from __future__ import annotations

import math
from typing import Any

# -- SED zero-point table (band -> zero_flux_jy, effective_wavelength_um) ------

_SED_ZERO_POINTS: dict[str, tuple[float, float]] = {
    # Gaia
    "phot_g_mean_mag": (3228.75, 0.623),
    "phot_bp_mean_mag": (3552.01, 0.511),
    "phot_rp_mean_mag": (2554.95, 0.777),
    # 2MASS
    "j_mag": (1594.0, 1.235),
    "h_mag": (1024.0, 1.662),
    "k_mag": (666.7, 2.159),
    # SDSS (AB system: F0 = 3631 Jy)
    "sdss_u": (3631.0, 0.354),
    "sdss_g": (3631.0, 0.477),
    "sdss_r": (3631.0, 0.623),
    "sdss_i": (3631.0, 0.763),
    "sdss_z": (3631.0, 0.913),
    # WISE
    "w1_mag": (309.54, 3.368),
    "w2_mag": (171.79, 4.618),
    "w3_mag": (31.674, 12.082),
    "w4_mag": (8.363, 22.194),
    # GALEX
    "fuv_mag": (3631.0, 0.154),
    "nuv_mag": (3631.0, 0.232),
    # Johnson (APASS/Hipparcos)
    "apass_b": (4063.0, 0.442),
    "apass_v": (3636.0, 0.540),
    "hip_vmag": (3636.0, 0.540),
}

LN10 = 2.302585092994046


def compute_sed(
    magnitudes: list[dict[str, Any]],
    teff: float | None = None,
) -> dict[str, Any]:
    """Convert magnitudes to flux (Jy) for SED construction.

    Each magnitude dict: {"band": str, "value": float, "error": float|None}
    """
    wavelengths: list[float] = []
    fluxes: list[float] = []
    errors: list[float | None] = []
    bands: list[str] = []

    for entry in magnitudes:
        band = entry["band"]
        mag = entry["value"]
        mag_err = entry.get("error")

        zp = _SED_ZERO_POINTS.get(band)
        if zp is None:
            continue

        f0, wl = zp
        flux = f0 * math.pow(10, -0.4 * mag)
        err = (flux * 0.4 * LN10 * abs(mag_err)) if mag_err is not None else None

        wavelengths.append(wl)
        fluxes.append(flux)
        errors.append(err)
        bands.append(band)

    result: dict[str, Any] = {
        "wavelengths_um": wavelengths,
        "fluxes_jy": fluxes,
        "errors_jy": errors,
        "bands": bands,
    }

    # Optional blackbody fit
    if teff is not None and len(wavelengths) >= 2:
        bb_wl, bb_fl = _blackbody_curve(wavelengths, fluxes, teff)
        result["blackbody_wavelengths_um"] = bb_wl
        result["blackbody_fluxes_jy"] = bb_fl

    return result


def _blackbody_curve(
    obs_wl: list[float],
    obs_flux: list[float],
    teff: float,
    n_points: int = 100,
) -> tuple[list[float], list[float]]:
    """Generate a scaled Planck blackbody curve."""
    h = 6.626e-34
    c = 2.998e8
    k = 1.381e-23

    def planck_jy(wl_um: float) -> float:
        lam = wl_um * 1e-6
        exp_arg = (h * c) / (lam * k * teff)
        if exp_arg > 500:
            return 0.0
        b_lam = (2 * h * c * c) / (lam**5 * (math.exp(exp_arg) - 1))
        b_nu = b_lam * lam * lam / c
        return b_nu * 1e26

    # Compute scale factor (geometric mean ratio in log space)
    log_sum = 0.0
    count = 0
    for wl, fl in zip(obs_wl, obs_flux, strict=True):
        bb = planck_jy(wl)
        if bb > 0 and fl > 0:
            log_sum += math.log(fl / bb)
            count += 1
    scale = math.exp(log_sum / count) if count > 0 else 1.0

    # Generate curve
    wl_min = min(obs_wl) * 0.5
    wl_max = max(obs_wl) * 2.0
    log_min = math.log10(wl_min)
    log_max = math.log10(wl_max)
    step = (log_max - log_min) / (n_points - 1)

    bb_wl: list[float] = []
    bb_fl: list[float] = []
    for i in range(n_points):
        wl = 10 ** (log_min + i * step)
        fl = planck_jy(wl) * scale
        if fl > 0:
            bb_wl.append(round(wl, 6))
            bb_fl.append(round(fl, 6))

    return bb_wl, bb_fl

"""Anomaly detection service for cross-matched astronomical data.

Ported from App-RefactorV3/src/services/anomaly/detector.py with
corrected Gaia EDR3 photometric transformations.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from backend.shared.formula_provider import FormulaProvider

logger = logging.getLogger(__name__)


class AnomalyType(StrEnum):
    PHOTOMETRIC = "photometric"
    ASTROMETRIC = "astrometric"
    COLOR = "color"
    MISSING = "missing"


@dataclass
class Anomaly:
    """A single detected anomaly."""

    source_id: str
    anomaly_type: AnomalyType
    severity: str
    sigma: float
    description: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = {
            "source_id": self.source_id,
            "anomaly_type": self.anomaly_type.value,
            "severity": self.severity,
            "sigma": round(self.sigma, 2),
            "description": self.description,
        }
        d.update(self.details)
        return d


def get_severity(sigma: float) -> str:
    if sigma >= 5:
        return "high"
    if sigma >= 3:
        return "medium"
    return "low"


def safe_source_id(row: Any) -> str:
    """Extract source_id from a row dict, handling NaN/float/type edge cases."""
    sid = row.get("source_id") if isinstance(row, dict) else getattr(row, "source_id", None)
    if sid is None:
        return "unknown"
    if isinstance(sid, float):
        if np.isnan(sid):
            return "unknown"
        return str(int(sid))
    sid_str = str(sid)
    if sid_str.lower() == "nan":
        return "unknown"
    return sid_str


def _safe_float(val: Any) -> float | None:
    """Convert to float, returning None for NaN/invalid."""
    if val is None:
        return None
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


def compute_anomaly_score(anomalies: list[Anomaly]) -> float:
    """Compute composite anomaly score (0-100) from weighted types."""
    if not anomalies:
        return 0

    weights = {
        AnomalyType.PHOTOMETRIC: 30,
        AnomalyType.ASTROMETRIC: 25,
        AnomalyType.COLOR: 20,
        AnomalyType.MISSING: 25,
    }

    score = 0.0
    for a in anomalies:
        base = weights.get(a.anomaly_type, 10)
        sigma_factor = min(a.sigma / 3, 3)
        score += base * sigma_factor

    return min(score, 100)


class AnomalyService:
    """Stateless anomaly detection for astronomical cross-match data."""

    def __init__(self, formulas: FormulaProvider | None = None) -> None:
        self._formulas = formulas

    # -- Coefficient helpers --------------------------------------------------

    def _coeff(self, key: str, param: str, default: Any) -> Any:
        if self._formulas is not None:
            return self._formulas.get_coefficient(key, param, default)
        return default

    # -- Photometric ----------------------------------------------------------

    def detect_photometric_anomalies(
        self, df: pd.DataFrame, sigma_threshold: float = 3.0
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
                    a = self._check_gaia_sdss(sid, gaia_g, bp_rp, sdss_g, sigma_threshold)
                    if a is not None:
                        anomalies.append(a)

                # Gaia/2MASS check (corrected EDR3 Table 5.7)
                k_mag = _safe_float(row.get("k_mag"))
                if k_mag is not None and bp_rp is not None:
                    a = self._check_gaia_2mass(sid, gaia_g, bp_rp, k_mag, sigma_threshold)
                    if a is not None:
                        anomalies.append(a)

        return anomalies

    def _check_gaia_sdss(
        self, sid: str, gaia_g: float, bp_rp: float, sdss_g: float, sigma_threshold: float
    ) -> Anomaly | None:
        """Gaia G vs SDSS g using corrected EDR3 polynomial (Table 5.6)."""
        k = "cosmic_queries.gaia_sdss_photometric"
        c0 = self._coeff(k, "c0", 0.2199)
        c1 = self._coeff(k, "c1", -0.6365)
        c2 = self._coeff(k, "c2", -0.1548)
        c3 = self._coeff(k, "c3", 0.0064)
        rms = self._coeff(k, "rms", 0.0745)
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
        self, sid: str, gaia_g: float, bp_rp: float, k_mag: float, sigma_threshold: float
    ) -> Anomaly | None:
        """Gaia G-Ks vs BP-RP using corrected EDR3 polynomial (Table 5.7)."""
        k = "cosmic_queries.gaia_2mass_photometric"
        c0 = self._coeff(k, "c0", -0.0981)
        c1 = self._coeff(k, "c1", 2.089)
        c2 = self._coeff(k, "c2", -0.1579)
        rms = self._coeff(k, "rms", 0.0855)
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

    # -- Astrometric ----------------------------------------------------------

    def detect_astrometric_anomalies(
        self, df: pd.DataFrame, sigma_threshold: float = 3.0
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

    # -- Color ----------------------------------------------------------------

    def detect_color_anomalies(
        self, df: pd.DataFrame, sigma_threshold: float = 3.0
    ) -> list[Anomaly]:
        anomalies: list[Anomaly] = []

        if "bp_rp" not in df.columns:
            return anomalies

        ck = "cosmic_queries.color_range_limits"
        bp_rp_min = self._coeff(ck, "bp_rp_min", -0.5)
        bp_rp_max = self._coeff(ck, "bp_rp_max", 5.0)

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

    # -- Missing crossmatch ---------------------------------------------------

    def detect_missing_crossmatch(self, df: pd.DataFrame) -> list[Anomaly]:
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

    # -- Full pipeline --------------------------------------------------------

    def analyze_crossmatch_data(
        self,
        data: list[dict[str, Any]],
        *,
        sigma_threshold: float = 3.0,
        detect_photometric: bool = True,
        detect_astrometric: bool = True,
        detect_color: bool = True,
        detect_missing: bool = True,
    ) -> dict[str, Any]:
        if not data:
            return self._empty_result()

        df = pd.DataFrame(data)
        all_anomalies = self._run_detectors(
            df,
            sigma_threshold,
            detect_photometric,
            detect_astrometric,
            detect_color,
            detect_missing,
        )
        return self._compute_statistics(all_anomalies, len(df))

    def _run_detectors(
        self,
        df: pd.DataFrame,
        sigma_threshold: float,
        detect_photometric: bool,
        detect_astrometric: bool,
        detect_color: bool,
        detect_missing: bool,
    ) -> list[Anomaly]:
        """Run enabled detectors and collect anomalies."""
        all_anomalies: list[Anomaly] = []

        detectors: list[tuple[str, Any]] = []
        if detect_photometric:
            detectors.append(("photometric", self.detect_photometric_anomalies))
        if detect_astrometric:
            detectors.append(("astrometric", self.detect_astrometric_anomalies))
        if detect_color:
            detectors.append(("color", self.detect_color_anomalies))

        for name, detector in detectors:
            try:
                result = detector(df, sigma_threshold)
                all_anomalies.extend(result)
            except Exception as e:
                logger.warning("Detector %s failed: %s", name, e, exc_info=True)

        if detect_missing:
            try:
                all_anomalies.extend(self.detect_missing_crossmatch(df))
            except Exception as e:
                logger.warning("Missing crossmatch detector failed: %s", e, exc_info=True)

        return all_anomalies

    @staticmethod
    def _compute_statistics(all_anomalies: list[Anomaly], total_sources: int) -> dict[str, Any]:
        """Compute statistics and build result dict from anomalies."""
        by_type: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        for a in all_anomalies:
            by_type[a.anomaly_type.value] = by_type.get(a.anomaly_type.value, 0) + 1
            by_severity[a.severity] = by_severity.get(a.severity, 0) + 1

        source_map: dict[str, list[Anomaly]] = {}
        for a in all_anomalies:
            source_map.setdefault(a.source_id, []).append(a)

        source_anomalies = {}
        top_list: list[dict[str, Any]] = []
        for sid, anoms in source_map.items():
            score = compute_anomaly_score(anoms)
            source_anomalies[sid] = {
                "score": round(score, 1),
                "anomalies": [a.to_dict() for a in anoms],
            }
            top_list.append(
                {
                    "source_id": sid,
                    "score": round(score, 1),
                    "anomalies": [a.to_dict() for a in anoms],
                }
            )

        top_list.sort(key=lambda x: x["score"], reverse=True)
        top_anomalies = top_list[:20]

        sources_with = len(source_map)
        anomaly_rate = (sources_with / total_sources * 100) if total_sources > 0 else 0

        return {
            "success": True,
            "total_sources": total_sources,
            "sources_with_anomalies": sources_with,
            "total_anomalies": len(all_anomalies),
            "anomaly_rate": round(anomaly_rate, 1),
            "by_type": by_type,
            "by_severity": by_severity,
            "top_anomalies": top_anomalies,
            "source_anomalies": source_anomalies,
        }

    @staticmethod
    def _empty_result() -> dict[str, Any]:
        return {
            "success": True,
            "total_sources": 0,
            "sources_with_anomalies": 0,
            "total_anomalies": 0,
            "anomaly_rate": 0,
            "by_type": {},
            "by_severity": {},
            "top_anomalies": [],
            "source_anomalies": {},
        }

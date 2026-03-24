"""Anomaly detection service for cross-matched astronomical data.

Ported from App-RefactorV3/src/services/anomaly/detector.py with
corrected Gaia EDR3 photometric transformations.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from backend.shared.anomaly.detectors import (
    detect_astrometric_anomalies,
    detect_color_anomalies,
    detect_missing_crossmatch,
    detect_photometric_anomalies,
)
from backend.shared.anomaly.models import Anomaly, compute_anomaly_score

if TYPE_CHECKING:
    import pandas as pd

    from backend.shared.formula_provider import FormulaProvider

logger = logging.getLogger(__name__)


class AnomalyService:
    """Stateless anomaly detection for astronomical cross-match data."""

    def __init__(self, formulas: FormulaProvider | None = None) -> None:
        self._formulas = formulas

    # -- Coefficient helpers --------------------------------------------------

    def _coeff(self, key: str, param: str, default: Any) -> Any:
        if self._formulas is not None:
            return self._formulas.get_coefficient(key, param, default)
        return default

    # -- Detector delegates (preserve public API) ------------------------------

    def detect_photometric_anomalies(
        self,
        df: pd.DataFrame,
        sigma_threshold: float = 3.0,
    ) -> list[Anomaly]:
        return detect_photometric_anomalies(df, sigma_threshold, self._coeff)

    def detect_astrometric_anomalies(
        self,
        df: pd.DataFrame,
        sigma_threshold: float = 3.0,
    ) -> list[Anomaly]:
        return detect_astrometric_anomalies(df, sigma_threshold)

    def detect_color_anomalies(
        self,
        df: pd.DataFrame,
        sigma_threshold: float = 3.0,
    ) -> list[Anomaly]:
        return detect_color_anomalies(df, sigma_threshold, self._coeff)

    def detect_missing_crossmatch(self, df: pd.DataFrame) -> list[Anomaly]:
        return detect_missing_crossmatch(df)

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
        import pandas as pd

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
            detectors.append(
                ("photometric", lambda d, s: detect_photometric_anomalies(d, s, self._coeff))
            )
        if detect_astrometric:
            detectors.append(("astrometric", lambda d, s: detect_astrometric_anomalies(d, s)))
        if detect_color:
            detectors.append(("color", lambda d, s: detect_color_anomalies(d, s, self._coeff)))

        for name, detector in detectors:
            try:
                result = detector(df, sigma_threshold)
                all_anomalies.extend(result)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                logger.warning("Detector %s failed: %s", name, e, exc_info=True)

        if detect_missing:
            try:
                all_anomalies.extend(detect_missing_crossmatch(df))
            except (ValueError, KeyError, TypeError, AttributeError) as e:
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

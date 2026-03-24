"""Data types and pure helper functions for anomaly detection."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

import numpy as np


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

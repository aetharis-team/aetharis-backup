"""Backward-compat re-export -- canonical location is backend.shared.anomaly."""

from backend.shared.anomaly import (  # noqa: F401
    Anomaly,
    AnomalyService,
    AnomalyType,
    compute_anomaly_score,
    get_severity,
    safe_source_id,
)

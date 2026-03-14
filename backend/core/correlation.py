"""Correlation ID propagation via contextvars for structured logging."""

from __future__ import annotations

import logging
from contextvars import ContextVar

correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def get_correlation_id() -> str | None:
    """Return the current correlation ID, or None if not set."""
    return correlation_id_var.get()


class CorrelationIdFilter(logging.Filter):
    """Inject correlation_id from contextvars into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = get_correlation_id()  # type: ignore[attr-defined]  # LogRecord extended dynamically
        return True

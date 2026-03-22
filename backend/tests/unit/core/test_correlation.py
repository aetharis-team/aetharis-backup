"""Tests for backend.core.correlation -- TDD: written before implementation."""

from __future__ import annotations

import logging

import pytest

from backend.core.correlation import (
    CorrelationIdFilter,
    correlation_id_var,
    get_correlation_id,
)

pytestmark = pytest.mark.unit


class TestCorrelationIdVar:
    """ContextVar for correlation ID."""

    def test_default_is_none(self) -> None:
        token = correlation_id_var.set(None)
        try:
            assert get_correlation_id() is None
        finally:
            correlation_id_var.reset(token)

    def test_set_and_get(self) -> None:
        token = correlation_id_var.set("abc-123")
        try:
            assert get_correlation_id() == "abc-123"
        finally:
            correlation_id_var.reset(token)


class TestCorrelationIdFilter:
    """Logging filter injects correlation_id into log records."""

    def test_adds_correlation_id_to_record(self) -> None:
        token = correlation_id_var.set("req-456")
        try:
            filt = CorrelationIdFilter()
            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="",
                lineno=0,
                msg="hello",
                args=(),
                exc_info=None,
            )
            filt.filter(record)
            assert record.correlation_id == "req-456"  # type: ignore[attr-defined]
        finally:
            correlation_id_var.reset(token)

    def test_none_when_not_set(self) -> None:
        token = correlation_id_var.set(None)
        try:
            filt = CorrelationIdFilter()
            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="",
                lineno=0,
                msg="msg",
                args=(),
                exc_info=None,
            )
            filt.filter(record)
            assert record.correlation_id is None  # type: ignore[attr-defined]
        finally:
            correlation_id_var.reset(token)

    def test_filter_returns_true(self) -> None:
        """Filter should never suppress records, only enrich them."""
        filt = CorrelationIdFilter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="msg",
            args=(),
            exc_info=None,
        )
        assert filt.filter(record) is True

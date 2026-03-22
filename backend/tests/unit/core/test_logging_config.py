"""Tests for backend.core.logging_config -- TDD: written before implementation."""

from __future__ import annotations

import json
import logging

import pytest

pytestmark = pytest.mark.unit


class TestSetupLoggingDev:
    """setup_logging in development mode uses pretty format."""

    def test_dev_handler_is_console(self) -> None:
        from backend.core.logging_config import setup_logging

        setup_logging(app_env="development", log_level="INFO")
        root = logging.getLogger()
        assert len(root.handlers) > 0

    def test_dev_formatter_is_not_json(self) -> None:
        from backend.core.logging_config import setup_logging

        setup_logging(app_env="development", log_level="INFO")
        root = logging.getLogger()
        handler = root.handlers[-1]
        assert not handler.formatter.__class__.__name__.startswith("JSON")


class TestSetupLoggingProd:
    """setup_logging in production mode uses JSONFormatter."""

    def test_prod_handler_uses_json_formatter(self) -> None:
        from backend.core.logging_config import JSONFormatter, setup_logging

        setup_logging(app_env="production", log_level="INFO")
        root = logging.getLogger()
        json_handlers = [h for h in root.handlers if isinstance(h.formatter, JSONFormatter)]
        assert len(json_handlers) >= 1


class TestJSONFormatter:
    """JSONFormatter produces valid JSON with expected fields."""

    def test_produces_valid_json(self) -> None:
        from backend.core.logging_config import JSONFormatter

        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="hello",
            args=(),
            exc_info=None,
        )
        output = formatter.format(record)
        parsed = json.loads(output)
        assert parsed["message"] == "hello"
        assert parsed["level"] == "INFO"
        assert "timestamp" in parsed

    def test_includes_exception_when_present(self) -> None:
        from backend.core.logging_config import JSONFormatter

        formatter = JSONFormatter()
        try:
            raise ValueError("test error")
        except ValueError:
            import sys

            record = logging.LogRecord(
                name="test",
                level=logging.ERROR,
                pathname="",
                lineno=0,
                msg="fail",
                args=(),
                exc_info=sys.exc_info(),
            )
        output = formatter.format(record)
        parsed = json.loads(output)
        assert "exception" in parsed
        assert "ValueError" in parsed["exception"]

    def test_includes_correlation_id_when_present(self) -> None:
        from backend.core.logging_config import JSONFormatter

        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="msg",
            args=(),
            exc_info=None,
        )
        record.correlation_id = "abc-123"  # type: ignore[attr-defined]
        output = formatter.format(record)
        parsed = json.loads(output)
        assert parsed["correlation_id"] == "abc-123"


class TestLogLevel:
    """setup_logging respects the log_level parameter."""

    def test_log_level_applied(self) -> None:
        from backend.core.logging_config import setup_logging

        setup_logging(app_env="development", log_level="WARNING")
        root = logging.getLogger()
        assert root.level == logging.WARNING

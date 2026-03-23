"""Tests for backend.api.v1.debug -- TDD: written before implementation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.v1.debug import router
from backend.core.config import get_settings
from backend.core.deps import get_current_user
from backend.core.exceptions import install_exception_handlers
from backend.core.models import User

pytestmark = pytest.mark.unit


def _make_debug_app() -> FastAPI:
    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    fake_user = MagicMock(spec=User)
    fake_user.id = "00000000-0000-0000-0000-000000000001"
    fake_user.email = "test@example.com"
    app.dependency_overrides[get_current_user] = lambda: fake_user
    return app


VALID_ERROR = {
    "message": "TypeError: Cannot read property 'foo' of undefined",
    "source": "http://localhost:5173/src/App.tsx",
    "lineno": 42,
    "colno": 12,
    "stack": "TypeError: Cannot read property 'foo' of undefined\n    at App.tsx:42:12",
    "type": "error",
    "timestamp": "2026-02-15T12:00:00.000Z",
    "url": "http://localhost:5173/modules/cosmic-queries",
    "userAgent": "Mozilla/5.0",
}


class TestClientErrorEndpoint:
    """POST /api/v1/debug/client-errors"""

    def test_accepts_valid_error_204(self) -> None:
        client = TestClient(_make_debug_app())
        resp = client.post("/api/v1/debug/client-errors", json=VALID_ERROR)
        assert resp.status_code == 204

    def test_accepts_minimal_error(self) -> None:
        client = TestClient(_make_debug_app())
        resp = client.post(
            "/api/v1/debug/client-errors",
            json={
                "message": "boom",
                "type": "unhandledrejection",
                "timestamp": "2026-02-15T12:00:00Z",
                "url": "http://localhost:5173/",
                "userAgent": "test",
            },
        )
        assert resp.status_code == 204

    def test_rejects_missing_fields_422(self) -> None:
        client = TestClient(_make_debug_app())
        resp = client.post("/api/v1/debug/client-errors", json={"message": "boom"})
        assert resp.status_code == 422

    def test_blocked_in_production(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("SECRET_KEY", "prod-secret-not-default-value-long-enough")
        monkeypatch.setenv("COOKIE_SECURE", "true")
        get_settings.cache_clear()
        try:
            client = TestClient(_make_debug_app())
            resp = client.post("/api/v1/debug/client-errors", json=VALID_ERROR)
            assert resp.status_code == 404
        finally:
            get_settings.cache_clear()
            monkeypatch.delenv("APP_ENV")
            monkeypatch.delenv("SECRET_KEY")
            monkeypatch.delenv("COOKIE_SECURE")

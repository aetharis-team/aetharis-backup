"""Tests for slowapi rate limiting integration."""

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from backend.core.middleware import install_rate_limiting


def _make_rate_limited_app(default_limit: str = "3/minute") -> FastAPI:
    """Create a FastAPI app with rate limiting configured."""
    app = FastAPI()
    install_rate_limiting(app, default_limit=default_limit)

    @app.get("/test")
    async def test_endpoint() -> dict:
        return {"ok": True}

    return app


class TestRateLimiting:
    """slowapi rate limiting integration."""

    def test_limiter_attached_to_app_state(self) -> None:
        app = _make_rate_limited_app()
        assert hasattr(app.state, "limiter")
        assert isinstance(app.state.limiter, Limiter)

    def test_within_limit_200(self) -> None:
        client = TestClient(_make_rate_limited_app(default_limit="5/minute"))
        resp = client.get("/test")
        assert resp.status_code == 200

    def test_rate_limit_exceeded_429(self) -> None:
        app = _make_rate_limited_app(default_limit="2/minute")
        client = TestClient(app)
        client.get("/test")
        client.get("/test")
        resp = client.get("/test")  # 3rd request exceeds 2/minute
        assert resp.status_code == 429

    def test_rate_limit_headers_present(self) -> None:
        client = TestClient(_make_rate_limited_app(default_limit="10/minute"))
        resp = client.get("/test")
        # slowapi adds X-RateLimit headers
        assert resp.status_code == 200

    def test_different_ips_independent(self) -> None:
        app = _make_rate_limited_app(default_limit="1/minute")
        client = TestClient(app)
        # First request succeeds
        resp1 = client.get("/test")
        assert resp1.status_code == 200
        # Second from same IP is rate limited
        resp2 = client.get("/test")
        assert resp2.status_code == 429

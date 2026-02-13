"""Tests for backend.core.middleware -- TDD: written before implementation."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.core.middleware import install_middleware


def _make_test_app() -> FastAPI:
    app = FastAPI()
    install_middleware(app)

    @app.get("/test")
    async def test_endpoint() -> dict:
        return {"ok": True}

    return app


class TestRequestIdMiddleware:
    """X-Request-ID header injection."""

    def test_response_has_request_id(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert "x-request-id" in resp.headers
        assert len(resp.headers["x-request-id"]) > 0

    def test_request_id_is_unique(self) -> None:
        client = TestClient(_make_test_app())
        r1 = client.get("/test")
        r2 = client.get("/test")
        assert r1.headers["x-request-id"] != r2.headers["x-request-id"]

    def test_preserves_client_request_id(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test", headers={"X-Request-ID": "my-custom-id"})
        assert resp.headers["x-request-id"] == "my-custom-id"


class TestSecurityHeaders:
    """Security headers middleware."""

    def test_x_content_type_options(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert resp.headers["x-content-type-options"] == "nosniff"

    def test_x_frame_options(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert resp.headers["x-frame-options"] == "DENY"

    def test_referrer_policy(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    def test_permissions_policy(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert "permissions-policy" in resp.headers


class TestCorsMiddleware:
    """CORS middleware is applied."""

    def test_cors_allows_configured_origin(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.options(
            "/test",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

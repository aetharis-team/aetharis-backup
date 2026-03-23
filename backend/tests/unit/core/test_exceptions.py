"""Tests for backend.core.exceptions -- TDD: written before implementation."""

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.core.correlation import correlation_id_var
from backend.core.exceptions import (
    AetharisError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    ServiceUnavailableError,
    install_exception_handlers,
)
from backend.core.middleware import RequestIdMiddleware

pytestmark = pytest.mark.unit


class TestExceptionClasses:
    """Exception hierarchy."""

    def test_aetharis_error_has_status_and_detail(self) -> None:
        err = AetharisError(status_code=400, detail="bad request")
        assert err.status_code == 400
        assert err.detail == "bad request"

    def test_not_found_error_defaults(self) -> None:
        err = NotFoundError("resource not found")
        assert err.status_code == 404
        assert err.detail == "resource not found"

    def test_conflict_error_defaults(self) -> None:
        err = ConflictError("already exists")
        assert err.status_code == 409
        assert err.detail == "already exists"

    def test_forbidden_error_defaults(self) -> None:
        err = ForbiddenError("access denied")
        assert err.status_code == 403
        assert err.detail == "access denied"

    def test_rate_limit_error_defaults(self) -> None:
        err = RateLimitError("too many requests")
        assert err.status_code == 429
        assert err.detail == "too many requests"

    def test_service_unavailable_error_defaults(self) -> None:
        err = ServiceUnavailableError("down")
        assert err.status_code == 503
        assert err.detail == "down"

    def test_all_inherit_from_aetharis_error(self) -> None:
        assert issubclass(NotFoundError, AetharisError)
        assert issubclass(ConflictError, AetharisError)
        assert issubclass(ForbiddenError, AetharisError)
        assert issubclass(RateLimitError, AetharisError)
        assert issubclass(ServiceUnavailableError, AetharisError)


class TestExceptionHandler:
    """Exception handler converts AetharisError to JSON."""

    def test_handler_returns_json_with_status(self) -> None:
        app = FastAPI()
        install_exception_handlers(app)

        @app.get("/fail")
        async def fail() -> None:
            raise NotFoundError("item not found")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/fail")
        assert resp.status_code == 404
        assert resp.json() == {"detail": "item not found"}

    def test_handler_conflict_409(self) -> None:
        app = FastAPI()
        install_exception_handlers(app)

        @app.get("/conflict")
        async def conflict() -> None:
            raise ConflictError("duplicate")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/conflict")
        assert resp.status_code == 409
        assert resp.json()["detail"] == "duplicate"

    def test_handler_http_exception_401(self) -> None:
        app = FastAPI()
        install_exception_handlers(app)

        @app.get("/unauthorized")
        async def unauthorized() -> None:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/unauthorized")
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Invalid credentials"

    def test_handler_rate_limit_429(self) -> None:
        app = FastAPI()
        install_exception_handlers(app)

        @app.get("/rate-limited")
        async def rate_limited() -> None:
            raise RateLimitError("too many requests")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/rate-limited")
        assert resp.status_code == 429
        assert resp.json()["detail"] == "too many requests"

    def test_handler_generic_exception_500(self) -> None:
        app = FastAPI()
        install_exception_handlers(app)

        @app.get("/crash")
        async def crash() -> None:
            raise RuntimeError("unexpected")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/crash")
        assert resp.status_code == 500
        assert resp.json()["detail"] == "Internal server error"


class TestExceptionHandlerCorrelationId:
    """Error responses include correlation_id when available."""

    def test_aetharis_error_includes_correlation_id(self) -> None:
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        install_exception_handlers(app)

        @app.get("/fail")
        async def fail() -> None:
            raise NotFoundError("gone")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/fail")
        body = resp.json()
        assert body["detail"] == "gone"
        assert "correlation_id" in body
        assert body["correlation_id"] == resp.headers["x-request-id"]

    def test_http_exception_includes_correlation_id(self) -> None:
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        install_exception_handlers(app)

        @app.get("/unauthorized")
        async def unauthorized() -> None:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/unauthorized")
        body = resp.json()
        assert body["detail"] == "Invalid credentials"
        assert "correlation_id" in body
        assert body["correlation_id"] == resp.headers["x-request-id"]

    def test_generic_error_includes_correlation_id(self) -> None:
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        install_exception_handlers(app)

        @app.get("/crash")
        async def crash() -> None:
            raise RuntimeError("unexpected")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/crash")
        body = resp.json()
        assert body["detail"] == "Internal server error"
        assert "correlation_id" in body

    def test_no_correlation_id_without_middleware(self) -> None:
        """Without RequestIdMiddleware, correlation_id should be absent."""
        token = correlation_id_var.set(None)
        try:
            app = FastAPI()
            install_exception_handlers(app)

            @app.get("/fail")
            async def fail() -> None:
                raise NotFoundError("gone")

            client = TestClient(app, raise_server_exceptions=False)
            resp = client.get("/fail")
            body = resp.json()
            assert "correlation_id" not in body
        finally:
            correlation_id_var.reset(token)

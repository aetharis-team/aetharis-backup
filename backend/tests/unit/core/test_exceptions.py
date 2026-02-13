"""Tests for backend.core.exceptions -- TDD: written before implementation."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.core.exceptions import (
    AetharisError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    install_exception_handlers,
)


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

    def test_service_unavailable_error_defaults(self) -> None:
        err = ServiceUnavailableError("down")
        assert err.status_code == 503
        assert err.detail == "down"

    def test_all_inherit_from_aetharis_error(self) -> None:
        assert issubclass(NotFoundError, AetharisError)
        assert issubclass(ConflictError, AetharisError)
        assert issubclass(ForbiddenError, AetharisError)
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

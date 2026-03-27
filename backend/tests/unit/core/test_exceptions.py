"""Tests for backend.core.exceptions -- TDD: written before implementation."""

from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.core.correlation import correlation_id_var
from backend.core.exceptions import (
    AetharisError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    DeletionNotRequestedError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    ServiceUnavailableError,
    _resolve_correlation_id,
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

    # -- Classes ajoutées pour couverture --

    def test_domain_validation_error_defaults(self) -> None:
        """DomainValidationError avec detail par défaut -> 422."""
        err = DomainValidationError()
        assert err.status_code == 422
        assert err.detail == "Validation error"

    def test_domain_validation_error_custom_detail(self) -> None:
        """DomainValidationError avec detail personnalisé."""
        err = DomainValidationError("champ invalide")
        assert err.status_code == 422
        assert err.detail == "champ invalide"
        assert isinstance(err, AetharisError)

    def test_authentication_error_defaults(self) -> None:
        """AuthenticationError avec detail par défaut -> 401."""
        err = AuthenticationError()
        assert err.status_code == 401
        assert err.detail == "Authentication failed"

    def test_authentication_error_custom_detail(self) -> None:
        """AuthenticationError avec detail personnalisé."""
        err = AuthenticationError("token expiré")
        assert err.status_code == 401
        assert err.detail == "token expiré"
        assert isinstance(err, AetharisError)

    def test_bad_request_error_defaults(self) -> None:
        """BadRequestError avec detail par défaut -> 400."""
        err = BadRequestError()
        assert err.status_code == 400
        assert err.detail == "Bad request"

    def test_bad_request_error_custom_detail(self) -> None:
        """BadRequestError avec detail personnalisé."""
        err = BadRequestError("paramètre manquant")
        assert err.status_code == 400
        assert err.detail == "paramètre manquant"
        assert isinstance(err, AetharisError)

    def test_deletion_not_requested_error_defaults(self) -> None:
        """DeletionNotRequestedError -> 409, hérite de ConflictError."""
        err = DeletionNotRequestedError()
        assert err.status_code == 409
        assert err.detail == "User has no active deletion request"
        assert isinstance(err, ConflictError)
        assert isinstance(err, AetharisError)

    def test_deletion_not_requested_error_custom_detail(self) -> None:
        """DeletionNotRequestedError avec detail personnalisé."""
        err = DeletionNotRequestedError("aucune demande active")
        assert err.status_code == 409
        assert err.detail == "aucune demande active"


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


class TestValidationErrorHandler:
    """Le handler RequestValidationError supprime la clé 'ctx' et retourne 422."""

    def test_validation_error_strips_ctx_key(self) -> None:
        """Les erreurs de validation ne doivent pas contenir la clé 'ctx'."""
        app = FastAPI()
        install_exception_handlers(app)

        from pydantic import BaseModel, field_validator

        class StrictBody(BaseModel):
            value: int

            @field_validator("value")
            @classmethod
            def must_be_positive(cls, v: int) -> int:
                if v < 0:
                    raise ValueError("doit être positif")
                return v

        @app.post("/validate")
        async def validate(body: StrictBody) -> dict:
            return {"value": body.value}

        client = TestClient(app, raise_server_exceptions=False)
        # Envoyer une valeur invalide (pas un int) pour déclencher RequestValidationError
        resp = client.post("/validate", json={"value": "not_a_number"})
        assert resp.status_code == 422
        body = resp.json()
        assert "detail" in body
        # Vérifier que 'ctx' est absent de chaque erreur
        for err in body["detail"]:
            assert "ctx" not in err

    def test_validation_error_includes_correlation_id(self) -> None:
        """Le handler validation_error inclut le correlation_id quand disponible."""
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        install_exception_handlers(app)

        from pydantic import BaseModel

        class StrictBody(BaseModel):
            value: int

        @app.post("/validate")
        async def validate(body: StrictBody) -> dict:
            return {"value": body.value}

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post("/validate", json={"value": "not_a_number"})
        assert resp.status_code == 422
        body = resp.json()
        assert "correlation_id" in body
        assert body["correlation_id"] == resp.headers["x-request-id"]

    def test_validation_error_structure(self) -> None:
        """La réponse 422 contient 'detail' comme liste d'erreurs."""
        app = FastAPI()
        install_exception_handlers(app)

        from pydantic import BaseModel

        class StrictBody(BaseModel):
            value: int

        @app.post("/validate")
        async def validate(body: StrictBody) -> dict:
            return {"value": body.value}

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post("/validate", json={})
        assert resp.status_code == 422
        body = resp.json()
        assert isinstance(body["detail"], list)
        assert len(body["detail"]) > 0
        # Chaque erreur doit contenir au minimum 'loc', 'msg', 'type'
        for err in body["detail"]:
            assert "loc" in err
            assert "msg" in err
            assert "type" in err


class TestStarletteHttpExceptionHandler:
    """Le handler StarletteHTTPException est distinct du handler FastAPI HTTPException."""

    def test_starlette_http_exception_returns_json(self) -> None:
        """Une StarletteHTTPException est convertie en JSONResponse."""
        app = FastAPI()
        install_exception_handlers(app)

        @app.get("/starlette-error")
        async def starlette_error() -> None:
            raise StarletteHTTPException(status_code=503, detail="Service down")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/starlette-error")
        assert resp.status_code == 503
        assert resp.json()["detail"] == "Service down"

    def test_starlette_http_exception_with_correlation_id(self) -> None:
        """StarletteHTTPException inclut le correlation_id via middleware."""
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        install_exception_handlers(app)

        @app.get("/starlette-error")
        async def starlette_error() -> None:
            raise StarletteHTTPException(status_code=502, detail="Bad Gateway")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/starlette-error")
        assert resp.status_code == 502
        body = resp.json()
        assert body["detail"] == "Bad Gateway"
        assert "correlation_id" in body
        assert body["correlation_id"] == resp.headers["x-request-id"]


class TestResolveCorrelationId:
    """Tests pour _resolve_correlation_id : 3 sources de résolution."""

    def test_from_request_state(self) -> None:
        """Source 1 : request.state.correlation_id est prioritaire."""
        request = MagicMock()
        request.state.correlation_id = "from-state"
        request.scope = {}

        result = _resolve_correlation_id(request)
        assert result == "from-state"

    def test_from_request_scope(self) -> None:
        """Source 2 : request.scope['correlation_id'] quand state n'a pas l'attribut."""
        request = MagicMock()
        # Simuler l'absence de correlation_id dans state
        request.state = MagicMock(spec=[])
        request.scope = {"correlation_id": "from-scope"}

        result = _resolve_correlation_id(request)
        assert result == "from-scope"

    def test_from_contextvars_fallback(self) -> None:
        """Source 3 : contextvars quand ni state ni scope ne contiennent l'ID."""
        request = MagicMock()
        request.state = MagicMock(spec=[])
        request.scope = {}

        token = correlation_id_var.set("from-contextvar")
        try:
            result = _resolve_correlation_id(request)
            assert result == "from-contextvar"
        finally:
            correlation_id_var.reset(token)

    def test_returns_none_when_no_source(self) -> None:
        """Aucune source disponible -> None."""
        request = MagicMock()
        request.state = MagicMock(spec=[])
        request.scope = {}

        token = correlation_id_var.set(None)
        try:
            result = _resolve_correlation_id(request)
            assert result is None
        finally:
            correlation_id_var.reset(token)

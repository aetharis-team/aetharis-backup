"""Structured exception hierarchy and handlers for Aetharis."""

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.core.correlation import get_correlation_id

logger = logging.getLogger(__name__)


class AetharisError(Exception):
    """Base exception for all Aetharis domain errors."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class NotFoundError(AetharisError):
    """Resource not found (404)."""

    def __init__(self, detail: str = "Not found") -> None:
        super().__init__(status_code=404, detail=detail)


class DomainValidationError(AetharisError):
    """Input validation error (422)."""

    def __init__(self, detail: str = "Validation error") -> None:
        super().__init__(status_code=422, detail=detail)


class ConflictError(AetharisError):
    """Resource conflict (409)."""

    def __init__(self, detail: str = "Conflict") -> None:
        super().__init__(status_code=409, detail=detail)


class DeletionNotRequestedError(ConflictError):
    """User has no active deletion request (409)."""

    def __init__(self, detail: str = "User has no active deletion request") -> None:
        super().__init__(detail=detail)


class ForbiddenError(AetharisError):
    """Access forbidden (403)."""

    def __init__(self, detail: str = "Forbidden") -> None:
        super().__init__(status_code=403, detail=detail)


class AuthenticationError(AetharisError):
    """Authentication failed (401)."""

    def __init__(self, detail: str = "Authentication failed") -> None:
        super().__init__(status_code=401, detail=detail)


class BadRequestError(AetharisError):
    """Bad request (400)."""

    def __init__(self, detail: str = "Bad request") -> None:
        super().__init__(status_code=400, detail=detail)


class RateLimitError(AetharisError):
    """Rate limit exceeded (429)."""

    def __init__(self, detail: str = "Rate limit exceeded") -> None:
        super().__init__(status_code=429, detail=detail)


class ServiceUnavailableError(AetharisError):
    """External service unavailable (503)."""

    def __init__(self, detail: str = "Service unavailable") -> None:
        super().__init__(status_code=503, detail=detail)


def _resolve_correlation_id(request: Request) -> str | None:
    """Get correlation_id from request.state, scope, or contextvars."""
    return (
        getattr(request.state, "correlation_id", None)
        or request.scope.get("correlation_id")
        or get_correlation_id()
    )


def _error_body(detail: str, request: Request) -> dict[str, str | None]:
    """Build a JSON error body with correlation_id when available."""
    body: dict[str, str | None] = {"detail": detail}
    cid = _resolve_correlation_id(request)
    if cid is not None:
        body["correlation_id"] = cid
    return body


def install_exception_handlers(app: FastAPI) -> None:
    """Register exception handlers on the FastAPI app."""

    @app.exception_handler(StarletteHTTPException)
    async def starlette_http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(str(exc.detail), request),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(str(exc.detail), request),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        # Strip 'ctx' from errors -- it may contain non-JSON-serializable objects
        # (e.g. ValueError instances from Pydantic field_validators).
        clean_errors = [{k: v for k, v in err.items() if k != "ctx"} for err in exc.errors()]
        body: dict[str, object] = {"detail": clean_errors}
        cid = _resolve_correlation_id(request)
        if cid is not None:
            body["correlation_id"] = cid
        return JSONResponse(status_code=422, content=body)

    @app.exception_handler(AetharisError)
    async def aetharis_error_handler(
        request: Request,
        exc: AetharisError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.detail, request),
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_body("Internal server error", request),
        )

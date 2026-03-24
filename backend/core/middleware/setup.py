"""Middleware installation: wire all middleware layers on the FastAPI app."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi.middleware.cors import CORSMiddleware

if TYPE_CHECKING:
    from fastapi import FastAPI

from backend.core.config import get_settings
from backend.core.middleware.rate_limiting import install_rate_limiting
from backend.core.middleware.request_id import RequestIdMiddleware
from backend.core.middleware.request_logging import RequestLoggingMiddleware
from backend.core.middleware.security_headers import SecurityHeadersMiddleware
from backend.core.middleware.tier_enforcement import (
    TierEnforcementMiddleware,
    _resolve_api_key_for_tier,
)

if TYPE_CHECKING:
    from backend.core.module_registry import ModuleRegistry
    from backend.core.usage import UsageTracker


def install_middleware(
    app: FastAPI,
    *,
    registry: ModuleRegistry | None = None,
    usage_tracker: UsageTracker | None = None,
    rate_limit_storage_uri: str | None = None,
) -> None:
    """Install all middleware on the app. Order matters (last added = first executed)."""
    settings = get_settings()

    # CORS (outermost -- must process preflight before other middleware)
    use_credentials = "*" not in settings.cors_origins_str
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=use_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"],
    )

    # Rate limiting (after CORS, before security headers)
    install_rate_limiting(app, storage_uri=rate_limit_storage_uri)

    # Security headers
    app.add_middleware(SecurityHeadersMiddleware)

    # Tier enforcement (after security headers, before request ID)
    if registry is not None:
        app.add_middleware(
            TierEnforcementMiddleware,
            registry=registry,
            usage_tracker=usage_tracker,
            api_key_resolver=_resolve_api_key_for_tier,
        )

    # Request logging (after tier enforcement, before request ID)
    app.add_middleware(RequestLoggingMiddleware)

    # Request ID (innermost -- runs first, sets correlation_id ContextVar)
    app.add_middleware(RequestIdMiddleware)

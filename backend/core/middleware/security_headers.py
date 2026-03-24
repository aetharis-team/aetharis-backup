"""Security headers middleware: CSP, HSTS, X-Frame-Options, etc."""

from __future__ import annotations

from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from backend.core.config import get_settings

if TYPE_CHECKING:
    from fastapi import Request, Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add standard security headers to all responses."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        settings = get_settings()
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        # HSTS only in production (behind TLS)
        if settings.app_env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        # CSP tailored for Cesium + Aladin Lite (fonts self-hosted, no external CDN needed)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' blob: 'wasm-unsafe-eval'; "
            "style-src 'self'; "
            "font-src 'self'; "
            "img-src 'self' data: blob: "
            "https://alasky.cds.unistra.fr https://alaskybis.cds.unistra.fr "
            "https://alasky.unistra.fr https://alaskybis.unistra.fr "
            "https://aladin.cds.unistra.fr https://tile.openstreetmap.org; "
            "worker-src 'self' blob:; "
            "connect-src 'self' "
            "https://alasky.cds.unistra.fr https://alaskybis.cds.unistra.fr "
            "https://alasky.unistra.fr https://alaskybis.unistra.fr "
            "https://aladin.cds.unistra.fr; "
            "frame-ancestors 'none'"
        )
        return response

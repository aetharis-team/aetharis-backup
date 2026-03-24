"""Request logging middleware: log method, path, status, and duration."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

if TYPE_CHECKING:
    from fastapi import Request, Response

logger = logging.getLogger(__name__)

_SKIP_LOG_PREFIXES = ("/health/",)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log request method, path, status, and duration for each HTTP request."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if any(path.startswith(p) for p in _SKIP_LOG_PREFIXES):
            return await call_next(request)

        start = time.monotonic()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration_ms = (time.monotonic() - start) * 1000
            logger.info(
                "%s %s %d %.1fms",
                request.method,
                path,
                status_code,
                duration_ms,
            )

"""Request ID middleware: inject/propagate X-Request-ID header."""

from __future__ import annotations

import re
import uuid
from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from backend.core.correlation import correlation_id_var

if TYPE_CHECKING:
    from fastapi import Request, Response


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Inject X-Request-ID header, populate ContextVar and request.state."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        raw_id = request.headers.get("x-request-id") or ""
        request_id = re.sub(r"[\r\n\x00-\x1f]", "", raw_id)[:64] or str(uuid.uuid4())
        request.state.correlation_id = request_id
        request.scope["correlation_id"] = request_id
        token = correlation_id_var.set(request_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            correlation_id_var.reset(token)

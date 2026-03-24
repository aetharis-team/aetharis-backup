"""Rate limiting: global slowapi limiter, per-route dependency, IP resolution."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable

    from fastapi import FastAPI

from fastapi import Request, Response

from backend.core.config import get_settings
from backend.core.exceptions import RateLimitError

logger = logging.getLogger(__name__)


def install_rate_limiting(
    app: FastAPI, *, default_limit: str | None = None, storage_uri: str | None = None
) -> None:
    """Install slowapi rate limiting on the app.

    SEC-2: uses Redis storage when available (fallback to in-memory).
    Pass storage_uri="memory://" in tests to avoid Redis dependency.
    """
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.middleware import SlowAPIMiddleware
    from slowapi.util import get_remote_address

    settings = get_settings()
    limit = default_limit or settings.rate_limit_default
    if storage_uri is not None:
        uri = storage_uri
    elif settings.app_env in ("development", "test"):
        uri = "memory://"
    elif settings.redis_url:
        uri = settings.redis_url
    else:
        uri = "memory://"

    limiter = Limiter(
        key_func=get_remote_address,
        default_limits=[limit],
        storage_uri=uri,
        swallow_errors=True,
        in_memory_fallback_enabled=(settings.app_env != "production"),
    )
    app.state.limiter = limiter

    async def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> Response:
        from backend.core.exceptions import _error_body

        body = _error_body(f"Rate limit exceeded: {exc.detail}", request)
        return Response(
            content=json.dumps(body),
            status_code=429,
            media_type="application/json",
        )

    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)  # type: ignore[arg-type]
    app.add_middleware(SlowAPIMiddleware)


def _is_trusted_proxy(peer_ip: str) -> bool:
    """Check if peer IP is in the trusted proxies CIDR list."""
    import ipaddress

    settings = get_settings()
    try:
        addr = ipaddress.ip_address(peer_ip)
    except ValueError:
        return False
    for cidr in settings.trusted_proxies:
        try:
            if addr in ipaddress.ip_network(cidr, strict=False):
                return True
        except ValueError:
            continue
    return False


def _get_client_ip(request: Request) -> str:
    """Extract real client IP, respecting X-Forwarded-For only from trusted proxies."""
    peer_ip = request.client.host if request.client else "unknown"
    if peer_ip != "unknown" and _is_trusted_proxy(peer_ip):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
    return peer_ip


class RateLimitDep:
    """FastAPI dependency for per-route rate limiting via limits library.

    SEC-2: stricter rate limits for auth endpoints (login, register).
    Uses the same storage backend as the global slowapi limiter.
    Accepts a string or a callable returning a string for lazy evaluation
    (needed when the limit comes from Settings, which isn't available at import time).
    """

    def __init__(self, limit_value: str | Callable[[], str]) -> None:
        self._limit_value = limit_value
        self._parsed: Any = None

    def _get_limit(self) -> Any:
        if self._parsed is None:
            from limits import parse

            raw = self._limit_value() if callable(self._limit_value) else self._limit_value
            self._parsed = parse(raw)
        return self._parsed

    async def __call__(self, request: Request) -> None:
        from limits.strategies import FixedWindowRateLimiter

        limiter = getattr(request.app.state, "limiter", None)
        if limiter is None:
            return
        strategy = FixedWindowRateLimiter(limiter._storage)
        key = _get_client_ip(request)
        if not strategy.hit(self._get_limit(), "auth", key):
            raise RateLimitError("Rate limit exceeded")

"""Middleware stack: request ID, security headers, CORS, tier enforcement, logging."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from jwt.exceptions import PyJWTError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from backend.core.base_module import ModuleTier
from backend.core.config import get_settings
from backend.core.correlation import correlation_id_var
from backend.core.exceptions import RateLimitError
from backend.core.quotas import resolve_module_subpath
from backend.core.security import decode_token

if TYPE_CHECKING:
    from backend.core.module_registry import ModuleRegistry
    from backend.core.usage import UsageTracker

logger = logging.getLogger(__name__)

_SKIP_LOG_PREFIXES = ("/health/",)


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


class TierEnforcementMiddleware(BaseHTTPMiddleware):
    """Enforce module tier access and usage quotas at the middleware level."""

    def __init__(
        self,
        app: Any,
        *,
        registry: ModuleRegistry,
        secret_key: str | None = None,
        usage_tracker: UsageTracker | None = None,
        api_key_resolver: Callable[[str], Awaitable[tuple[str, str] | None]] | None = None,
    ) -> None:
        super().__init__(app)
        self._registry = registry
        self._secret_key = secret_key or get_settings().secret_key
        self._usage_tracker = usage_tracker
        self._api_key_resolver = api_key_resolver

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)

        resolved = resolve_module_subpath(request.url.path)
        if resolved is None:
            return await call_next(request)
        module_name, sub_path = resolved

        auth = await self._resolve_auth_context(request)
        if isinstance(auth, Response):
            return auth
        if auth is None:
            return await call_next(request)
        role, user_id = auth

        module = self._registry.get(module_name)
        if (
            module
            and module.manifest.tier == ModuleTier.PREMIUM
            and role == "user"
            and not self._is_public_subpath(sub_path, module.manifest.public_endpoints)
        ):
            return self._json_response(403, {"detail": "Premium subscription required"})

        quota_response = await self._enforce_quota(user_id, module_name, role)
        if quota_response is not None:
            return quota_response

        return await call_next(request)

    async def _resolve_auth_context(self, request: Request) -> tuple[str, str] | Response | None:
        """Resolve (role, user_id) from JWT or API key.

        Returns tuple for success, None to skip enforcement, Response for errors.
        """
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            api_key = request.headers.get("x-api-key")
            if not api_key or not self._api_key_resolver:
                return None
            return await self._api_key_resolver(api_key)

        token = auth_header[7:]
        try:
            payload = decode_token(token, self._secret_key)
        except PyJWTError:
            return None
        except Exception as exc:
            logger.error(
                "Unexpected error decoding token in TierEnforcement: %s", exc,
                exc_info=True,
            )
            return self._json_response(500, {"detail": "Internal server error"})

        role = payload.get("role", "user")
        user_id = payload.get("user_id") or payload.get("sub", "")
        return (role, user_id)

    async def _enforce_quota(self, user_id: str, module_name: str, role: str) -> Response | None:
        """Check and increment quota. Returns 429 Response if exceeded, None otherwise."""
        if not self._usage_tracker:
            return None
        if role == "admin":
            await self._usage_tracker.increment(user_id, module_name)
            return None
        allowed = await self._usage_tracker.check_and_increment(user_id, module_name, role)
        if not allowed:
            return self._json_response(429, {"detail": "Quota exceeded"})
        return None

    @staticmethod
    def _is_public_subpath(sub_path: str, public_endpoints: frozenset[str]) -> bool:
        """Check if a sub-path matches any declared public endpoint prefix."""
        return any(
            sub_path == prefix or sub_path.startswith(prefix + "/") for prefix in public_endpoints
        )

    @staticmethod
    def _json_response(status_code: int, body: dict[str, Any]) -> Response:
        cid = correlation_id_var.get()
        if cid is not None:
            body["correlation_id"] = cid
        return Response(
            content=json.dumps(body),
            status_code=status_code,
            media_type="application/json",
        )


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


async def _resolve_api_key_for_tier(api_key: str) -> tuple[str, str] | None:
    """Resolve an API key to (role, user_id) for tier enforcement.

    Uses the lazy engine singleton from deps -- available after app startup.
    Returns None if the key is invalid, expired, or DB is unreachable.
    """
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from backend.core.api_key_repository import ApiKeyRepository
    from backend.core.deps import _get_engine
    from backend.core.security import hash_api_key

    key_hash = hash_api_key(api_key)
    try:
        engine = _get_engine()
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            repo = ApiKeyRepository(session)
            user = await repo.resolve_user_by_key_hash(key_hash)
            if not user:
                return None
            return (user.role, str(user.id))
    except (SQLAlchemyError, OSError):
        logger.warning(
            "API key resolution failed in TierEnforcement key_hash_prefix=%s",
            key_hash[:8],
            exc_info=True,
        )
        return None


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

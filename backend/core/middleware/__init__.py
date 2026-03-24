"""Middleware stack: request ID, security headers, CORS, tier enforcement, logging."""

from backend.core.middleware.rate_limiting import (
    RateLimitDep,
    _get_client_ip,
    install_rate_limiting,
)
from backend.core.middleware.request_id import RequestIdMiddleware
from backend.core.middleware.request_logging import RequestLoggingMiddleware
from backend.core.middleware.security_headers import SecurityHeadersMiddleware
from backend.core.middleware.setup import install_middleware
from backend.core.middleware.tier_enforcement import (
    TierEnforcementMiddleware,
    _resolve_api_key_for_tier,
)

__all__ = [
    "RateLimitDep",
    "RequestIdMiddleware",
    "RequestLoggingMiddleware",
    "SecurityHeadersMiddleware",
    "TierEnforcementMiddleware",
    "_get_client_ip",
    "_resolve_api_key_for_tier",
    "install_middleware",
    "install_rate_limiting",
]

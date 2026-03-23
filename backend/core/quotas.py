"""Tier-based quota configuration and path-to-module resolution."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Pattern: /api/v1/modules/<module-slug>/...
_MODULE_PATH_RE = re.compile(r"^/api/v1/modules/([a-z0-9-]+)")


@dataclass(frozen=True)
class QuotaConfig:
    """Quota limits for a module within a tier."""

    daily_requests: int  # -1 = unlimited
    monthly_requests: int  # -1 = unlimited


TIER_QUOTAS: dict[str, dict[str, QuotaConfig]] = {
    "user": {
        "cosmic_queries": QuotaConfig(50, 500),
        "discovery_engine": QuotaConfig(30, 300),
        "launch_risk": QuotaConfig(0, 0),
        "globe_3d": QuotaConfig(0, 0),
    },
    "premium": {
        "cosmic_queries": QuotaConfig(500, 10000),
        "discovery_engine": QuotaConfig(300, 6000),
        "launch_risk": QuotaConfig(200, 4000),
        "globe_3d": QuotaConfig(200, 4000),
    },
    "admin": {
        "cosmic_queries": QuotaConfig(-1, -1),
        "discovery_engine": QuotaConfig(-1, -1),
        "launch_risk": QuotaConfig(-1, -1),
        "globe_3d": QuotaConfig(-1, -1),
    },
}


def get_quota(role: str, module: str) -> QuotaConfig | None:
    """Return the QuotaConfig for a role/module pair, or None if invalid."""
    tier = TIER_QUOTAS.get(role)
    if tier is None:
        return None
    return tier.get(module)


def resolve_module_from_path(path: str) -> str | None:
    """Extract module name (snake_case) from a request path, or None."""
    match = _MODULE_PATH_RE.match(path)
    if not match:
        return None
    slug = match.group(1)  # e.g. "launch-risk"
    return slug.replace("-", "_")  # -> "launch_risk"


def resolve_module_subpath(path: str) -> tuple[str, str] | None:
    """Extract module name (snake_case) and sub-path from a request path, or None.

    Example: "/api/v1/modules/launch-risk/sites" -> ("launch_risk", "/sites")
    """
    match = _MODULE_PATH_RE.match(path)
    if not match:
        return None
    slug = match.group(1)
    return (slug.replace("-", "_"), path[match.end() :] or "/")

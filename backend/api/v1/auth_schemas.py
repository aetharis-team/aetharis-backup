"""RGPD-specific response schemas for auth endpoints."""

from typing import Any

from pydantic import BaseModel


class ProfileUpdateRequest(BaseModel):
    """Profile update input (RGPD)."""

    newsletter_opt_in: bool | None = None


class DeletionResponse(BaseModel):
    """Account deletion request response."""

    message: str
    grace_period_hours: int = 48


class GDPRExportResponse(BaseModel):
    """GDPR data export (RGPD portability, Art. 20)."""

    profile: dict[str, Any]
    api_keys: list[dict[str, Any]]
    settings: list[dict[str, Any]]
    cosmic_queries: dict[str, Any]
    discovery_engine: dict[str, Any]
    launch_risk: dict[str, Any]
    globe_3d: dict[str, Any]
    formula_overrides: list[dict[str, Any]]
    exported_at: str

"""RGPD-specific response schemas for auth endpoints."""

from typing import Any

from pydantic import BaseModel, Field


class ProfileUpdateRequest(BaseModel):
    """Profile update input (RGPD)."""

    newsletter_opt_in: bool | None = Field(
        None,
        description="Updated newsletter opt-in preference; True to subscribe, False to unsubscribe, None to leave unchanged",
    )


class DeletionResponse(BaseModel):
    """Account deletion request response."""

    message: str = Field(
        description="Human-readable confirmation message describing the deletion request outcome"
    )
    grace_period_hours: int = Field(
        48,
        description="Number of hours before the account is permanently deleted; default 48 hours (RGPD grace period)",
    )


class GDPRExportResponse(BaseModel):
    """GDPR data export (RGPD portability, Art. 20)."""

    profile: dict[str, Any] = Field(
        description="User profile data export (email, role, consent dates, preferences)"
    )
    api_keys: list[dict[str, Any]] = Field(
        description="List of user API key records (metadata only, secret values excluded)"
    )
    settings: list[dict[str, Any]] = Field(
        description="List of user application settings records as key-value dicts"
    )
    cosmic_queries: dict[str, Any] = Field(
        description="Exported user data from the cosmic-queries module"
    )
    discovery_engine: dict[str, Any] = Field(
        description="Exported user data from the discovery-engine module"
    )
    launch_risk: dict[str, Any] = Field(
        description="Exported user data from the launch-risk module (assessment history)"
    )
    globe_3d: dict[str, Any] = Field(
        description="Exported user data from the globe-3d module (saved views, tracked objects)"
    )
    formula_overrides: list[dict[str, Any]] = Field(
        description="List of user-defined formula override records"
    )
    exported_at: str = Field(
        description="ISO 8601 UTC date-time string when this GDPR export was generated"
    )

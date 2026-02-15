"""RGPD-specific response schemas for auth endpoints."""

from pydantic import BaseModel


class ProfileUpdateRequest(BaseModel):
    """Profile update input (RGPD)."""

    newsletter_opt_in: bool | None = None


class DeletionResponse(BaseModel):
    """Account deletion request response."""

    message: str
    grace_period_hours: int = 48

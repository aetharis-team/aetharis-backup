"""Pydantic schemas for auth requests and responses."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.core.models import UserRole


class RegisterRequest(BaseModel):
    """User registration input."""

    email: EmailStr
    password: str = Field(min_length=12, max_length=72)
    consent: bool
    newsletter_opt_in: bool = False

    @field_validator("consent")
    @classmethod
    def consent_must_be_true(cls, v: bool) -> bool:
        if not v:
            msg = "You must accept the privacy policy to register"
            raise ValueError(msg)
        return v


class LoginRequest(BaseModel):
    """User login input.

    email is str (not EmailStr) intentionally: login is a DB lookup, not an
    email format validation. Re-validating here would reject reserved TLDs
    (e.g. .test, .local) used in QA environments, returning 422 instead of 401.
    """

    email: str
    password: str = Field(min_length=1, max_length=72)


class LoginResponse(BaseModel):
    """SEC-1: login response with access token only (refresh in httpOnly cookie)."""

    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    """Public user data (no password)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
    consented_at: datetime | None = None
    newsletter_opt_in: bool = False
    deletion_requested_at: datetime | None = None

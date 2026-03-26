"""Pydantic schemas for auth requests and responses."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.core.models import UserRole


class RegisterRequest(BaseModel):
    """User registration input."""

    email: EmailStr = Field(description="User's email address; used as unique login identifier")
    password: str = Field(
        min_length=12,
        max_length=72,
        description="Account password; minimum 12 characters, maximum 72 characters (bcrypt limit)",
    )
    consent: bool = Field(
        description="Explicit acceptance of the privacy policy; must be True to register"
    )
    newsletter_opt_in: bool = Field(
        False,
        description="True if the user opts in to newsletter communications; defaults to False",
    )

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

    email: str = Field(
        description="User's email address as a raw string (not re-validated to support QA TLDs such as .test and .local)"
    )
    password: str = Field(
        min_length=1,
        max_length=72,
        description="Account password submitted for authentication; maximum 72 characters (bcrypt limit)",
    )


class LoginResponse(BaseModel):
    """SEC-1: login response with access token only (refresh in httpOnly cookie)."""

    access_token: str = Field(
        description="Short-lived JWT access token to be sent in the Authorization header as Bearer"
    )
    token_type: str = Field(
        "bearer", description="Token scheme; always 'bearer' per OAuth2 convention"
    )


class UserResponse(BaseModel):
    """Public user data (no password)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID = Field(description="Unique UUID identifier for the user account")
    email: str = Field(description="User's registered email address")
    role: UserRole = Field(
        description="User's assigned role (e.g. 'user', 'admin'); determines access permissions"
    )
    is_active: bool = Field(
        description="True if the user account is active and permitted to authenticate"
    )
    created_at: datetime = Field(description="UTC date-time when the user account was created")
    consented_at: datetime | None = Field(
        None,
        description="UTC date-time when the user explicitly accepted the privacy policy; None if not yet recorded",
    )
    newsletter_opt_in: bool = Field(
        False, description="True if the user has opted in to newsletter communications"
    )
    deletion_requested_at: datetime | None = Field(
        None,
        description="UTC date-time when the user requested account deletion (RGPD); None if no deletion requested",
    )

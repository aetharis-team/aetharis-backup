"""Pydantic schemas for auth requests and responses."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """User registration input."""

    email: EmailStr
    password: str = Field(min_length=8)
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
    """User login input."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """JWT token pair response (legacy -- used by tests with both tokens)."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LoginResponse(BaseModel):
    """SEC-1: login response with access token only (refresh in httpOnly cookie)."""

    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    """Public user data (no password)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    role: str
    is_active: bool
    created_at: datetime
    consented_at: datetime | None = None
    newsletter_opt_in: bool = False
    deletion_requested_at: datetime | None = None


class ApiKeyCreate(BaseModel):
    """API key creation input."""

    name: str


class ApiKeyResponse(BaseModel):
    """API key data (no secret)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    key_prefix: str
    created_at: datetime
    expires_at: datetime | None = None

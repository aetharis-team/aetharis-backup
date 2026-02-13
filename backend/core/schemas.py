"""Pydantic schemas for auth requests and responses."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """User registration input."""

    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    """User login input."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """JWT token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    """Public user data (no password)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    role: str
    is_active: bool
    created_at: datetime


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

"""Tests for backend.core.schemas -- TDD: written before implementation."""

import uuid
from datetime import datetime

import pytest
from pydantic import ValidationError

from backend.core.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)


class TestRegisterRequest:
    """Registration input validation."""

    def test_register_request_valid(self) -> None:
        req = RegisterRequest(email="valid@example.com", password="securepass123", consent=True)
        assert req.email == "valid@example.com"
        assert req.password == "securepass123"

    def test_register_request_invalid_email(self) -> None:
        with pytest.raises(ValidationError):
            RegisterRequest(email="not-an-email", password="securepass123", consent=True)

    def test_register_request_short_password(self) -> None:
        with pytest.raises(ValidationError):
            RegisterRequest(email="valid@example.com", password="short", consent=True)


class TestLoginRequest:
    """Login input validation."""

    def test_login_request_valid(self) -> None:
        req = LoginRequest(email="user@example.com", password="mypassword")
        assert req.email == "user@example.com"
        assert req.password == "mypassword"


class TestTokenResponse:
    """Token response output."""

    def test_token_response_fields(self) -> None:
        resp = TokenResponse(access_token="acc", refresh_token="ref")
        assert resp.access_token == "acc"
        assert resp.refresh_token == "ref"
        assert resp.token_type == "bearer"


class TestUserResponse:
    """User response output -- no password leak."""

    def test_user_response_no_password(self) -> None:
        resp = UserResponse(
            id=uuid.uuid4(),
            email="user@example.com",
            role="user",
            is_active=True,
            created_at=datetime.now(),
        )
        data = resp.model_dump()
        assert "hashed_password" not in data
        assert "password" not in data
        assert data["email"] == "user@example.com"

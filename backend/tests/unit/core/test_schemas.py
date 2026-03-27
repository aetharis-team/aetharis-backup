"""Tests for backend.core.schemas -- TDD: written before implementation."""

import uuid
from datetime import datetime

import pytest
from pydantic import ValidationError

from backend.core.models import UserRole
from backend.core.schemas import (
    LoginRequest,
    RegisterRequest,
    UserResponse,
)

pytestmark = pytest.mark.unit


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

    def test_regression_f176_register_rejects_long_password(self) -> None:
        """Passwords > 72 chars must be rejected (bcrypt truncates at 72 bytes)."""
        long_pw = "a" * 73
        with pytest.raises(ValidationError, match="at most 72"):
            RegisterRequest(email="valid@example.com", password=long_pw, consent=True)

    def test_register_accepts_max_length_password(self) -> None:
        req = RegisterRequest(email="valid@example.com", password="a" * 72, consent=True)
        assert len(req.password) == 72


class TestLoginRequest:
    """Login input validation."""

    def test_login_request_valid(self) -> None:
        req = LoginRequest(email="user@example.com", password="mypassword")
        assert req.email == "user@example.com"
        assert req.password == "mypassword"

    def test_regression_f176_login_rejects_long_password(self) -> None:
        """Passwords > 72 chars must be rejected (bcrypt truncates at 72 bytes)."""
        long_pw = "a" * 73
        with pytest.raises(ValidationError, match="at most 72"):
            LoginRequest(email="user@example.com", password=long_pw)

    def test_login_rejects_empty_password(self) -> None:
        with pytest.raises(ValidationError):
            LoginRequest(email="user@example.com", password="")


class TestUserResponse:
    """User response output -- no password leak."""

    def test_user_response_no_password(self) -> None:
        resp = UserResponse(
            id=uuid.uuid4(),
            email="user@example.com",
            role=UserRole.USER,
            is_active=True,
            created_at=datetime.now(),
        )
        data = resp.model_dump()
        assert "hashed_password" not in data
        assert "password" not in data
        assert data["email"] == "user@example.com"

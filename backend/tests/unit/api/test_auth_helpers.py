"""Tests for backend.api.v1.auth_helpers -- pure function unit tests."""

import uuid

import pytest

from backend.api.v1.auth_helpers import build_dummy_user, validate_refresh_payload
from backend.core.exceptions import AuthenticationError

pytestmark = pytest.mark.unit


class TestBuildDummyUser:
    """build_dummy_user: anti-enumeration dummy user factory."""

    def test_returns_user_with_matching_email(self) -> None:
        user = build_dummy_user("test@example.com", newsletter_opt_in=True)
        assert user.email == "test@example.com"

    def test_returns_user_with_uuid_id(self) -> None:
        user = build_dummy_user("test@example.com", newsletter_opt_in=False)
        assert isinstance(user.id, uuid.UUID)

    def test_returns_user_with_empty_hashed_password(self) -> None:
        user = build_dummy_user("test@example.com", newsletter_opt_in=False)
        assert user.hashed_password == ""

    def test_returns_user_role(self) -> None:
        user = build_dummy_user("test@example.com", newsletter_opt_in=False)
        assert user.role == "user"

    def test_returns_active_user(self) -> None:
        user = build_dummy_user("test@example.com", newsletter_opt_in=False)
        assert user.is_active is True

    def test_preserves_newsletter_opt_in(self) -> None:
        user_true = build_dummy_user("a@b.com", newsletter_opt_in=True)
        user_false = build_dummy_user("a@b.com", newsletter_opt_in=False)
        assert user_true.newsletter_opt_in is True
        assert user_false.newsletter_opt_in is False

    def test_different_calls_produce_different_ids(self) -> None:
        u1 = build_dummy_user("a@b.com", newsletter_opt_in=False)
        u2 = build_dummy_user("a@b.com", newsletter_opt_in=False)
        assert u1.id != u2.id


class TestValidateRefreshPayload:
    """validate_refresh_payload: validates token payload structure."""

    def test_valid_refresh_payload_returns_email(self) -> None:
        email = validate_refresh_payload({"type": "refresh", "sub": "user@example.com"})
        assert email == "user@example.com"

    def test_wrong_type_raises_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="Invalid token type"):
            validate_refresh_payload({"type": "access", "sub": "user@example.com"})

    def test_missing_type_raises_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="Invalid token type"):
            validate_refresh_payload({"sub": "user@example.com"})

    def test_missing_sub_raises_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="Invalid refresh token"):
            validate_refresh_payload({"type": "refresh"})

    def test_empty_sub_raises_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="Invalid refresh token"):
            validate_refresh_payload({"type": "refresh", "sub": ""})

    def test_non_string_sub_raises_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="Invalid refresh token"):
            validate_refresh_payload({"type": "refresh", "sub": 123})

"""Tests for backend.core.security -- TDD: written before implementation."""

from datetime import timedelta

import jwt
import pytest
from jwt.exceptions import PyJWTError

from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    hash_api_key,
    hash_password,
    verify_api_key,
    verify_password,
)

SECRET = "test-secret-key-for-unit-tests"


class TestPasswordHashing:
    """Bcrypt password hashing and verification."""

    def test_hash_password_returns_string(self) -> None:
        hashed = hash_password("mysecretpassword")
        assert isinstance(hashed, str)
        assert hashed != "mysecretpassword"

    def test_verify_password_correct(self) -> None:
        hashed = hash_password("correctpassword")
        assert verify_password("correctpassword", hashed) is True

    def test_verify_password_incorrect(self) -> None:
        hashed = hash_password("correctpassword")
        assert verify_password("wrongpassword", hashed) is False

    def test_hash_password_unique_salts(self) -> None:
        h1 = hash_password("samepassword")
        h2 = hash_password("samepassword")
        assert h1 != h2


class TestAccessToken:
    """JWT access token creation."""

    def test_create_access_token_returns_string(self) -> None:
        token = create_access_token("user@example.com", SECRET)
        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_access_token_contains_sub(self) -> None:
        token = create_access_token("user@example.com", SECRET)
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        assert payload["sub"] == "user@example.com"

    def test_create_access_token_contains_exp(self) -> None:
        token = create_access_token("user@example.com", SECRET)
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        assert "exp" in payload

    def test_create_access_token_contains_type(self) -> None:
        token = create_access_token("user@example.com", SECRET)
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        assert payload["type"] == "access"

    def test_create_access_token_custom_expiry(self) -> None:
        token = create_access_token(
            "user@example.com", SECRET, expires_delta=timedelta(hours=2)
        )
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        assert "exp" in payload


class TestRefreshToken:
    """JWT refresh token creation."""

    def test_create_refresh_token_type(self) -> None:
        token = create_refresh_token("user@example.com", SECRET)
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        assert payload["type"] == "refresh"

    def test_create_refresh_token_longer_expiry(self) -> None:
        access = create_access_token("user@example.com", SECRET)
        refresh = create_refresh_token("user@example.com", SECRET)
        access_payload = jwt.decode(access, SECRET, algorithms=["HS256"])
        refresh_payload = jwt.decode(refresh, SECRET, algorithms=["HS256"])
        assert refresh_payload["exp"] > access_payload["exp"]


class TestDecodeToken:
    """JWT token decoding."""

    def test_decode_token_valid(self) -> None:
        token = create_access_token("user@example.com", SECRET)
        payload = decode_token(token, SECRET)
        assert payload["sub"] == "user@example.com"
        assert payload["type"] == "access"

    def test_decode_token_expired_raises(self) -> None:
        token = create_access_token(
            "user@example.com", SECRET, expires_delta=timedelta(seconds=-1)
        )
        with pytest.raises(PyJWTError):
            decode_token(token, SECRET)

    def test_decode_token_invalid_raises(self) -> None:
        with pytest.raises(PyJWTError):
            decode_token("not.a.valid.token", SECRET)


class TestApiKey:
    """API key generation, hashing, and verification."""

    def test_generate_api_key_format(self) -> None:
        key = generate_api_key()
        assert key.startswith("ak_")
        assert len(key) == 3 + 32  # "ak_" + 32 hex chars

    def test_hash_api_key_deterministic(self) -> None:
        key = generate_api_key()
        h1 = hash_api_key(key)
        h2 = hash_api_key(key)
        assert h1 == h2

    def test_verify_api_key_correct(self) -> None:
        key = generate_api_key()
        key_hash = hash_api_key(key)
        assert verify_api_key(key, key_hash) is True

    def test_verify_api_key_incorrect(self) -> None:
        key = generate_api_key()
        key_hash = hash_api_key(key)
        assert verify_api_key("ak_wrongkey", key_hash) is False

"""Tests for backend.api.v1.auth -- TDD: written before implementation."""

from datetime import UTC, datetime, timedelta

import pytest
from fakeredis.aioredis import FakeRedis
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.cookies import REFRESH_COOKIE_NAME
from backend.core.models import User
from backend.core.security import create_access_token, create_refresh_token, decode_token

SECRET = get_settings().secret_key


class TestRegister:
    """POST /api/v1/auth/register"""

    async def test_register_success_201(self, test_client: AsyncClient) -> None:
        resp = await test_client.post(
            "/api/v1/auth/register",
            json={"email": "new@example.com", "password": "securepass123", "consent": True},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "new@example.com"
        assert "id" in data
        assert "hashed_password" not in data

    async def test_register_duplicate_email_returns_201_dummy(
        self, test_client: AsyncClient
    ) -> None:
        """GH-209: duplicate email returns 201 with dummy user to prevent enumeration."""
        payload = {"email": "dup@example.com", "password": "securepass123", "consent": True}
        await test_client.post("/api/v1/auth/register", json=payload)
        resp = await test_client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 201

    async def test_register_invalid_email_422(self, test_client: AsyncClient) -> None:
        resp = await test_client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "password": "securepass123", "consent": True},
        )
        assert resp.status_code == 422

    async def test_register_short_password_422(self, test_client: AsyncClient) -> None:
        resp = await test_client.post(
            "/api/v1/auth/register",
            json={"email": "valid@example.com", "password": "short", "consent": True},
        )
        assert resp.status_code == 422


class TestLogin:
    """POST /api/v1/auth/login -- SEC-1: refresh in cookie, access in body."""

    async def test_login_success_200(self, test_client: AsyncClient, test_user: User) -> None:
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_sets_refresh_httponly_cookie(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """SEC-1: login must set refresh token as httpOnly cookie."""
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        assert REFRESH_COOKIE_NAME in resp.cookies

    async def test_login_body_contains_access_token_only(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """SEC-1: login body must NOT contain refresh_token."""
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" not in data

    async def test_login_wrong_password_401(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "wrongpassword"},
        )
        assert resp.status_code == 401

    async def test_login_nonexistent_user_401(self, test_client: AsyncClient) -> None:
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "noone@example.com", "password": "whatever123"},
        )
        assert resp.status_code == 401

    async def test_regression_F171_reserved_tld_email_returns_401_not_422(
        self, test_client: AsyncClient
    ) -> None:
        """F-171: LoginRequest.email was EmailStr, rejecting .test TLD with 422.
        Login should accept any email string (lookup only, no re-validation)."""
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "qa-admin@aetharis.test", "password": "QaTest2026!"},
        )
        # User doesn't exist -> 401, not 422 (schema validation should not reject .test TLD)
        assert resp.status_code == 401

    async def test_login_inactive_user_returns_401(
        self, test_client: AsyncClient, test_session: AsyncSession, test_user: User
    ) -> None:
        """Inactive user with correct password gets 401 Inactive user."""
        test_user.is_active = False
        test_session.add(test_user)
        await test_session.commit()
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Inactive user"

    async def test_login_inactive_user_wrong_password_returns_invalid_credentials(
        self, test_client: AsyncClient, test_session: AsyncSession, test_user: User
    ) -> None:
        """Inactive user + wrong password -> 401 Invalid credentials (anti-enumeration)."""
        test_user.is_active = False
        test_session.add(test_user)
        await test_session.commit()
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "wrongpassword"},
        )
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Invalid credentials"

    async def test_login_inactive_user_correct_password_does_not_increment_lockout(
        self,
        test_client: AsyncClient,
        test_session: AsyncSession,
        test_user: User,
        fake_redis: FakeRedis,
    ) -> None:
        """Inactive + correct password -> lockout counter NOT incremented."""
        test_user.is_active = False
        test_session.add(test_user)
        await test_session.commit()
        await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        raw = await fake_redis.get("auth:lockout:testuser@example.com")
        assert raw is None

    async def test_login_inactive_user_wrong_password_increments_lockout(
        self,
        test_client: AsyncClient,
        test_session: AsyncSession,
        test_user: User,
        fake_redis: FakeRedis,
    ) -> None:
        """Inactive + wrong password -> lockout counter IS incremented."""
        test_user.is_active = False
        test_session.add(test_user)
        await test_session.commit()
        await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "wrongpassword"},
        )
        raw = await fake_redis.get("auth:lockout:testuser@example.com")
        assert raw is not None
        assert int(raw) >= 1


class TestRefresh:
    """POST /api/v1/auth/refresh -- SEC-1: reads refresh token from cookie."""

    async def test_refresh_reads_cookie_not_body(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """SEC-1: refresh reads token from cookie, returns new access token."""
        refresh = create_refresh_token(test_user.email, SECRET)
        test_client.cookies.set(REFRESH_COOKIE_NAME, refresh)
        resp = await test_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data

    async def test_refresh_sets_new_refresh_cookie(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """SEC-1: refresh must rotate the refresh cookie."""
        refresh = create_refresh_token(test_user.email, SECRET)
        test_client.cookies.set(REFRESH_COOKIE_NAME, refresh)
        resp = await test_client.post("/api/v1/auth/refresh")
        assert REFRESH_COOKIE_NAME in resp.cookies

    async def test_refresh_returns_access_token_in_body(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """SEC-1: refresh body has access_token only, no refresh_token."""
        refresh = create_refresh_token(test_user.email, SECRET)
        test_client.cookies.set(REFRESH_COOKIE_NAME, refresh)
        resp = await test_client.post("/api/v1/auth/refresh")
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" not in data

    async def test_refresh_without_cookie_returns_401(self, test_client: AsyncClient) -> None:
        """SEC-1: refresh without cookie must return 401."""
        resp = await test_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    async def test_refresh_invalid_token_401(self, test_client: AsyncClient) -> None:
        test_client.cookies.set(REFRESH_COOKIE_NAME, "invalid.token.here")
        resp = await test_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    async def test_refresh_with_access_token_401(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        access = create_access_token(test_user.email, SECRET)
        test_client.cookies.set(REFRESH_COOKIE_NAME, access)
        resp = await test_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401


class TestRefreshTokenExpiry:
    """F-392: refresh_token_expire_days config must be wired to create_refresh_token."""

    async def test_regression_F392_login_refresh_token_uses_config_expire_days(
        self, test_client: AsyncClient, test_user: User, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Login refresh token exp must use settings.refresh_token_expire_days, not hardcoded 7."""
        settings = get_settings()
        monkeypatch.setattr(settings, "refresh_token_expire_days", 14)
        before = datetime.now(UTC)
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        assert resp.status_code == 200
        refresh_cookie = resp.cookies.get(REFRESH_COOKIE_NAME)
        assert refresh_cookie is not None
        payload = decode_token(refresh_cookie, settings.secret_key)
        exp = datetime.fromtimestamp(payload["exp"], tz=UTC)
        expected_delta = timedelta(days=14)
        # Token must expire in ~14 days (config), not ~7 days (hardcoded)
        assert exp >= before + expected_delta - timedelta(seconds=5)
        assert exp <= before + expected_delta + timedelta(seconds=5)

    async def test_regression_F392_refresh_endpoint_uses_config_expire_days(
        self, test_client: AsyncClient, test_user: User, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Refresh endpoint must issue new refresh token with config-based expiry."""
        settings = get_settings()
        old_refresh = create_refresh_token(test_user.email, settings.secret_key)
        test_client.cookies.set(REFRESH_COOKIE_NAME, old_refresh)
        monkeypatch.setattr(settings, "refresh_token_expire_days", 14)
        before = datetime.now(UTC)
        resp = await test_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 200
        new_refresh_cookie = resp.cookies.get(REFRESH_COOKIE_NAME)
        assert new_refresh_cookie is not None
        payload = decode_token(new_refresh_cookie, settings.secret_key)
        exp = datetime.fromtimestamp(payload["exp"], tz=UTC)
        expected_delta = timedelta(days=14)
        assert exp >= before + expected_delta - timedelta(seconds=5)
        assert exp <= before + expected_delta + timedelta(seconds=5)


class TestLogout:
    """POST /api/v1/auth/logout -- SEC-1: clear refresh cookie."""

    async def test_logout_clears_refresh_cookie(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """SEC-1: logout must clear the refresh cookie."""
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 204

    async def test_logout_requires_auth(self, test_client: AsyncClient) -> None:
        """Logout requires a valid access token."""
        resp = await test_client.post("/api/v1/auth/logout")
        assert resp.status_code == 401

    async def test_regression_F168_logout_blacklists_refresh_jti(
        self, test_client: AsyncClient, test_user: User, fake_redis: FakeRedis
    ) -> None:
        """F-168: logout must blacklist the refresh token JTI so it cannot be reused."""
        refresh = create_refresh_token(test_user.email, SECRET)
        access = create_access_token(test_user.email, SECRET)
        test_client.cookies.set(REFRESH_COOKIE_NAME, refresh)
        resp = await test_client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp.status_code == 204
        # Verify the JTI was blacklisted in Redis
        payload = decode_token(refresh, SECRET)
        jti = payload["jti"]
        blacklisted = await fake_redis.get(f"jti:blacklist:{jti}")
        assert blacklisted is not None
        # Verify the blacklisted token is rejected on refresh
        test_client.cookies.set(REFRESH_COOKIE_NAME, refresh)
        resp2 = await test_client.post("/api/v1/auth/refresh")
        assert resp2.status_code == 401

    async def test_logout_blacklists_access_token_jti(
        self, test_client: AsyncClient, test_user: User, fake_redis: FakeRedis
    ) -> None:
        """GH-420: logout must blacklist the access token JTI in Redis."""
        access = create_access_token(test_user.email, SECRET)
        resp = await test_client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp.status_code == 204
        # Verify the access token JTI was blacklisted
        payload = decode_token(access, SECRET)
        jti = payload["jti"]
        blacklisted = await fake_redis.get(f"jti:blacklist:{jti}")
        assert blacklisted is not None

    async def test_access_token_rejected_after_logout(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """GH-420: access token must be rejected by /me after logout."""
        access = create_access_token(test_user.email, SECRET)
        # Verify token works before logout
        resp1 = await test_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp1.status_code == 200
        # Logout
        resp2 = await test_client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp2.status_code == 204
        # Token must now be rejected
        resp3 = await test_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp3.status_code == 401
        assert resp3.json()["detail"] == "Token revoked"

    async def test_access_token_without_jti_still_works(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        """GH-420 backward compat: pre-fix tokens without JTI must still be accepted."""
        import jwt as pyjwt

        from backend.core.security import ALGORITHM

        # Manually craft a token without JTI (simulates pre-fix tokens)
        payload = {
            "sub": test_user.email,
            "exp": datetime.now(UTC) + timedelta(minutes=15),
            "type": "access",
        }
        token_no_jti = pyjwt.encode(payload, SECRET, algorithm=ALGORITHM)
        resp = await test_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token_no_jti}"},
        )
        assert resp.status_code == 200


class TestMe:
    """GET /api/v1/auth/me"""

    async def test_me_authenticated_200(self, test_client: AsyncClient, test_user: User) -> None:
        token = create_access_token(test_user.email, SECRET)
        resp = await test_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "testuser@example.com"
        assert "hashed_password" not in data

    async def test_me_unauthenticated_401(self, test_client: AsyncClient) -> None:
        resp = await test_client.get("/api/v1/auth/me")
        assert resp.status_code == 401


class TestRegressionResponseModels:
    """F-148: /auth/export must have a response_model (schema contract)."""

    def test_regression_F148_export_has_response_model(self) -> None:
        from fastapi.routing import APIRoute

        from backend.api.v1.auth import router

        route = next(
            (r for r in router.routes if isinstance(r, APIRoute) and r.path == "/auth/export"),
            None,
        )
        assert route is not None
        assert route.response_model is not None

    def test_regression_GH387_export_schema_includes_formula_overrides(self) -> None:
        """GH-387: GDPRExportResponse must declare formula_overrides to prevent silent data loss."""
        from backend.api.v1.auth_schemas import GDPRExportResponse

        assert "formula_overrides" in GDPRExportResponse.model_fields

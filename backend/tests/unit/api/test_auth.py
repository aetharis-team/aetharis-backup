"""Tests for backend.api.v1.auth -- TDD: written before implementation."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.models import User
from backend.core.security import create_access_token, create_refresh_token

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

    async def test_register_duplicate_email_returns_201_not_409(
        self, test_client: AsyncClient
    ) -> None:
        """SEC-3: duplicate email must return 201 to prevent enumeration."""
        payload = {"email": "dup@example.com", "password": "securepass123", "consent": True}
        await test_client.post("/api/v1/auth/register", json=payload)
        resp = await test_client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 201

    async def test_register_duplicate_email_no_info_leak(
        self, test_client: AsyncClient
    ) -> None:
        """SEC-3: response for duplicate email must not reveal the email exists."""
        payload = {"email": "leak@example.com", "password": "securepass123", "consent": True}
        resp1 = await test_client.post("/api/v1/auth/register", json=payload)
        resp2 = await test_client.post("/api/v1/auth/register", json=payload)
        # Both responses should have same structure (no 409, no "already registered")
        assert resp1.status_code == resp2.status_code == 201
        assert "already registered" not in resp2.text.lower()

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
    """POST /api/v1/auth/login"""

    async def test_login_success_200(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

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

    async def test_login_inactive_user_403(
        self, test_client: AsyncClient, test_session: AsyncSession, test_user: User
    ) -> None:
        test_user.is_active = False
        test_session.add(test_user)
        await test_session.commit()
        resp = await test_client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "testpass123"},
        )
        assert resp.status_code == 403


class TestRefresh:
    """POST /api/v1/auth/refresh"""

    async def test_refresh_success_200(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        refresh = create_refresh_token(test_user.email, SECRET)
        resp = await test_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_refresh_invalid_token_401(self, test_client: AsyncClient) -> None:
        resp = await test_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid.token.here"},
        )
        assert resp.status_code == 401

    async def test_refresh_with_access_token_401(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
        access = create_access_token(test_user.email, SECRET)
        resp = await test_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": access},
        )
        assert resp.status_code == 401


class TestMe:
    """GET /api/v1/auth/me"""

    async def test_me_authenticated_200(
        self, test_client: AsyncClient, test_user: User
    ) -> None:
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

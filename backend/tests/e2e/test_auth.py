"""E2E tests for auth endpoints (/api/v1/auth/)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from httpx import AsyncClient

pytestmark = pytest.mark.e2e

AUTH = "/api/v1/auth"


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------


class TestRegister:
    async def test_register_success(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "newuser@e2e-test.com",
                "password": "securepass123!",
                "consent": True,
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "newuser@e2e-test.com"
        assert data["role"] == "user"
        assert data["is_active"] is True
        assert "id" in data

    async def test_register_duplicate_anti_enumeration(self, e2e_client: AsyncClient) -> None:
        """Anti-enumeration: always returns 201 even for duplicate emails."""
        payload = {
            "email": "dup@e2e-test.com",
            "password": "securepass123!",
            "consent": True,
        }
        r1 = await e2e_client.post(f"{AUTH}/register", json=payload)
        assert r1.status_code == 201
        r2 = await e2e_client.post(f"{AUTH}/register", json=payload)
        assert r2.status_code == 201

    async def test_register_no_consent_422(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "noconsent@e2e-test.com",
                "password": "securepass123!",
                "consent": False,
            },
        )
        assert resp.status_code == 422

    async def test_register_short_password_422(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "shortpw@e2e-test.com",
                "password": "short",
                "consent": True,
            },
        )
        assert resp.status_code == 422

    async def test_register_invalid_email_422(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "not-an-email",
                "password": "securepass123!",
                "consent": True,
            },
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


class TestLogin:
    async def test_login_success(self, e2e_client: AsyncClient) -> None:
        # Register first
        await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "login@e2e-test.com",
                "password": "securepass123!",
                "consent": True,
            },
        )
        resp = await e2e_client.post(
            f"{AUTH}/login",
            json={"email": "login@e2e-test.com", "password": "securepass123!"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        # Refresh cookie should be set
        assert "aetharis_refresh" in resp.cookies

    async def test_login_wrong_password_401(self, e2e_client: AsyncClient) -> None:
        await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "wrongpw@e2e-test.com",
                "password": "securepass123!",
                "consent": True,
            },
        )
        resp = await e2e_client.post(
            f"{AUTH}/login",
            json={"email": "wrongpw@e2e-test.com", "password": "wrongpassword!!"},
        )
        assert resp.status_code == 401

    async def test_login_nonexistent_user_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(
            f"{AUTH}/login",
            json={"email": "ghost@e2e-test.com", "password": "securepass123!"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------------


class TestRefresh:
    async def test_refresh_without_cookie_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(f"{AUTH}/refresh")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------


class TestLogout:
    async def test_logout_success(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.post(f"{AUTH}/logout", headers=user_headers)
        assert resp.status_code == 204

    async def test_logout_no_token_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(f"{AUTH}/logout")
        assert resp.status_code == 401

    async def test_access_token_revoked_after_logout(self, e2e_client: AsyncClient) -> None:
        """GH-420: login -> /me 200 -> logout -> /me 401."""
        # Register + login
        await e2e_client.post(
            f"{AUTH}/register",
            json={
                "email": "revoke@e2e-test.com",
                "password": "securepass123!",
                "consent": True,
            },
        )
        login_resp = await e2e_client.post(
            f"{AUTH}/login",
            json={"email": "revoke@e2e-test.com", "password": "securepass123!"},
        )
        assert login_resp.status_code == 200
        access_token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        # /me must succeed before logout
        me_resp = await e2e_client.get(f"{AUTH}/me", headers=headers)
        assert me_resp.status_code == 200

        # Logout
        logout_resp = await e2e_client.post(f"{AUTH}/logout", headers=headers)
        assert logout_resp.status_code == 204

        # /me must fail after logout
        me_resp2 = await e2e_client.get(f"{AUTH}/me", headers=headers)
        assert me_resp2.status_code == 401


# ---------------------------------------------------------------------------
# Me
# ---------------------------------------------------------------------------


class TestMe:
    async def test_me_success(self, e2e_client: AsyncClient, user_headers: dict[str, str]) -> None:
        resp = await e2e_client.get(f"{AUTH}/me", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "e2e_user@e2e-test.com"
        assert data["role"] == "user"
        assert "id" in data
        assert "created_at" in data

    async def test_me_no_token_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(f"{AUTH}/me")
        assert resp.status_code == 401

    async def test_me_invalid_token_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(
            f"{AUTH}/me", headers={"Authorization": "Bearer invalid.jwt.token"}
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GDPR Export
# ---------------------------------------------------------------------------


class TestExport:
    async def test_export_success(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.get(f"{AUTH}/export", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "profile" in data
        assert "exported_at" in data

    async def test_export_no_token_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.get(f"{AUTH}/export")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Delete Account
# ---------------------------------------------------------------------------


class TestDeleteAccount:
    async def test_delete_account_success(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.post(f"{AUTH}/delete-account", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "message" in data
        assert data["grace_period_hours"] == 48

    async def test_delete_account_no_token_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.post(f"{AUTH}/delete-account")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Cancel Deletion
# ---------------------------------------------------------------------------


class TestCancelDeletion:
    async def test_cancel_deletion_no_pending(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        # Cancel without requesting deletion first -- should reject (no deletion pending)
        resp = await e2e_client.post(f"{AUTH}/cancel-deletion", headers=user_headers)
        assert resp.status_code == 409


# ---------------------------------------------------------------------------
# Profile Update
# ---------------------------------------------------------------------------


class TestProfileUpdate:
    async def test_update_newsletter(
        self, e2e_client: AsyncClient, user_headers: dict[str, str]
    ) -> None:
        resp = await e2e_client.patch(
            f"{AUTH}/profile",
            headers=user_headers,
            json={"newsletter_opt_in": True},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["newsletter_opt_in"] is True

    async def test_profile_no_token_401(self, e2e_client: AsyncClient) -> None:
        resp = await e2e_client.patch(f"{AUTH}/profile", json={"newsletter_opt_in": True})
        assert resp.status_code == 401

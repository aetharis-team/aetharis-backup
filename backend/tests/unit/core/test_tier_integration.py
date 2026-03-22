"""Integration tests: tier middleware + module routers."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.core.base_module import ModuleManifest, ModuleTier
from backend.core.deps import get_current_user
from backend.core.middleware import TierEnforcementMiddleware
from backend.core.models import User
from backend.core.security import create_access_token

pytestmark = pytest.mark.unit

SECRET = "test-secret-key-for-unit-tests-ok"


def _make_mock_registry() -> MagicMock:
    registry = MagicMock()

    def _get(name: str) -> MagicMock | None:
        tiers = {
            "cosmic_queries": ModuleTier.FREE,
            "discovery_engine": ModuleTier.FREE,
            "launch_risk": ModuleTier.PREMIUM,
            "globe_3d": ModuleTier.PREMIUM,
        }
        if name not in tiers:
            return None
        mod = MagicMock()
        mod.manifest = ModuleManifest(
            name=name,
            display_name=name.replace("_", " ").title(),
            description=f"{name} module",
            version="1.0.0",
            tier=tiers[name],
        )
        return mod

    registry.get = _get
    return registry


def _make_fake_user() -> User:
    user = MagicMock(spec=User)
    user.id = "00000000-0000-0000-0000-000000000001"
    user.email = "test@example.com"
    user.role = "user"
    user.is_active = True
    return user


def _make_integration_app() -> FastAPI:
    """App with tier middleware and module-like endpoints using get_current_user."""
    app = FastAPI()
    registry = _make_mock_registry()
    fake_user = _make_fake_user()

    app.add_middleware(
        TierEnforcementMiddleware,
        registry=registry,
        secret_key=SECRET,
    )

    # Override get_current_user to return fake user
    app.dependency_overrides[get_current_user] = lambda: fake_user

    # Simulated module endpoints
    @app.get("/api/v1/modules/cosmic-queries/ask")
    async def cosmic_ask() -> dict:
        return {"answer": "42"}

    @app.get("/api/v1/modules/launch-risk/sites")
    async def lr_sites() -> dict:
        return {"sites": []}

    @app.get("/api/v1/modules/globe-3d/czml")
    async def globe_czml() -> dict:
        return {"czml": []}

    return app


def _token(role: str) -> str:
    return create_access_token("test@example.com", SECRET, role=role)


class TestFreeModulesAccessible:
    """Free modules accessible to free users."""

    def test_cosmic_queries_free_user(self) -> None:
        client = TestClient(_make_integration_app())
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {_token('user')}"},
        )
        assert resp.status_code == 200


class TestPremiumModulesBlocked:
    """All premium module endpoints blocked for free users via middleware."""

    def test_launch_risk_free_user_403(self) -> None:
        client = TestClient(_make_integration_app())
        resp = client.get(
            "/api/v1/modules/launch-risk/sites",
            headers={"Authorization": f"Bearer {_token('user')}"},
        )
        assert resp.status_code == 403

    def test_globe_3d_free_user_403(self) -> None:
        client = TestClient(_make_integration_app())
        resp = client.get(
            "/api/v1/modules/globe-3d/czml",
            headers={"Authorization": f"Bearer {_token('user')}"},
        )
        assert resp.status_code == 403


class TestPremiumModulesAccessible:
    """Premium modules accessible to premium/admin users."""

    def test_launch_risk_premium_200(self) -> None:
        client = TestClient(_make_integration_app())
        resp = client.get(
            "/api/v1/modules/launch-risk/sites",
            headers={"Authorization": f"Bearer {_token('premium')}"},
        )
        assert resp.status_code == 200

    def test_globe_3d_admin_200(self) -> None:
        client = TestClient(_make_integration_app())
        resp = client.get(
            "/api/v1/modules/globe-3d/czml",
            headers={"Authorization": f"Bearer {_token('admin')}"},
        )
        assert resp.status_code == 200

"""Tests for admin endpoints -- TDD: written before implementation."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.security import create_access_token, hash_password
from backend.shared.cache import RedisCache

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

MODULE_PREFIX = "/api/v1/admin"


@pytest.fixture
def admin_app(test_engine: AsyncEngine) -> FastAPI:
    from backend.api.v1.admin import router as admin_router
    from backend.core.deps import get_cache, get_db
    from backend.core.exceptions import install_exception_handlers

    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(admin_router, prefix="/api/v1")

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    test_cache = RedisCache(redis=FakeRedis(), prefix="test")

    async def override_get_cache():
        return test_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache

    return app


@pytest.fixture
async def admin_client(admin_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=admin_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def admin_user_db(test_session: AsyncSession) -> User:
    user = User(
        email="admin@example.com",
        hashed_password=hash_password("testpass123"),
        role=UserRole.ADMIN,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
async def regular_user_db(test_session: AsyncSession) -> User:
    user = User(
        email="regular@example.com",
        hashed_password=hash_password("testpass123"),
        role=UserRole.USER,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def admin_headers(admin_user_db: User) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(admin_user_db.email, settings.secret_key, role="admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def regular_headers(regular_user_db: User) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(regular_user_db.email, settings.secret_key, role="user")
    return {"Authorization": f"Bearer {token}"}


# -- List users ---------------------------------------------------------------


class TestListUsers:
    @pytest.mark.anyio
    async def test_admin_200(self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db):
        resp = await admin_client.get(f"{MODULE_PREFIX}/users", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["users"]) >= 2

    @pytest.mark.anyio
    async def test_non_admin_403(self, admin_client: AsyncClient, regular_headers, regular_user_db):
        resp = await admin_client.get(f"{MODULE_PREFIX}/users", headers=regular_headers)
        assert resp.status_code == 403

    @pytest.mark.anyio
    async def test_unauthenticated_401(self, admin_client: AsyncClient):
        resp = await admin_client.get(f"{MODULE_PREFIX}/users")
        assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_pagination(self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db):
        resp = await admin_client.get(
            f"{MODULE_PREFIX}/users?limit=1&offset=0", headers=admin_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["users"]) == 1
        assert data["total"] >= 2

    @pytest.mark.anyio
    async def test_filter_by_role(self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db):
        resp = await admin_client.get(
            f"{MODULE_PREFIX}/users?role=admin", headers=admin_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert all(u["role"] == "admin" for u in data["users"])


# -- Update role --------------------------------------------------------------


class TestUpdateRole:
    @pytest.mark.anyio
    async def test_admin_update_200(
        self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db
    ):
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/{regular_user_db.id}/role",
            json={"role": "premium"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "premium"

    @pytest.mark.anyio
    async def test_non_admin_403(
        self, admin_client: AsyncClient, regular_headers, regular_user_db
    ):
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/{regular_user_db.id}/role",
            json={"role": "premium"},
            headers=regular_headers,
        )
        assert resp.status_code == 403

    @pytest.mark.anyio
    async def test_user_not_found_404(
        self, admin_client: AsyncClient, admin_headers, admin_user_db
    ):
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/00000000-0000-0000-0000-000000000099/role",
            json={"role": "premium"},
            headers=admin_headers,
        )
        assert resp.status_code == 404

    @pytest.mark.anyio
    async def test_promote_to_premium(
        self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db
    ):
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/{regular_user_db.id}/role",
            json={"role": "premium"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "premium"

    @pytest.mark.anyio
    async def test_promote_to_admin(
        self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db
    ):
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/{regular_user_db.id}/role",
            json={"role": "admin"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "admin"

    @pytest.mark.anyio
    async def test_downgrade_to_user(
        self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db
    ):
        # First promote
        await admin_client.patch(
            f"{MODULE_PREFIX}/users/{regular_user_db.id}/role",
            json={"role": "premium"},
            headers=admin_headers,
        )
        # Then downgrade
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/{regular_user_db.id}/role",
            json={"role": "user"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "user"

    @pytest.mark.anyio
    async def test_cannot_demote_self(
        self, admin_client: AsyncClient, admin_headers, admin_user_db
    ):
        resp = await admin_client.patch(
            f"{MODULE_PREFIX}/users/{admin_user_db.id}/role",
            json={"role": "user"},
            headers=admin_headers,
        )
        assert resp.status_code == 400


# -- Get usage ----------------------------------------------------------------


class TestGetUsage:
    @pytest.mark.anyio
    async def test_admin_200(
        self, admin_client: AsyncClient, admin_headers, admin_user_db, regular_user_db
    ):
        resp = await admin_client.get(
            f"{MODULE_PREFIX}/usage/{regular_user_db.id}", headers=admin_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "modules" in data

    @pytest.mark.anyio
    async def test_non_admin_403(
        self, admin_client: AsyncClient, regular_headers, regular_user_db
    ):
        resp = await admin_client.get(
            f"{MODULE_PREFIX}/usage/{regular_user_db.id}", headers=regular_headers
        )
        assert resp.status_code == 403

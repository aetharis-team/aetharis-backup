"""Fixtures for Globe 3D module tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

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


@pytest.fixture
def g3d_app(test_engine: AsyncEngine) -> FastAPI:
    """App with Globe3DModule registered and deps overridden."""
    from backend.core.deps import get_cache, get_db
    from backend.core.exceptions import install_exception_handlers
    from backend.core.module_registry import ModuleRegistry
    from backend.modules.globe_3d import Globe3DModule

    fresh_registry = ModuleRegistry()
    fresh_registry.register(Globe3DModule())

    app = FastAPI()
    install_exception_handlers(app)
    fresh_registry.mount_routes(app)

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
async def g3d_client(g3d_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=g3d_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def g3d_auth_headers(test_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(test_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def g3d_premium_user(test_session: AsyncSession) -> User:
    """Create a PREMIUM user in the DB."""
    user = User(
        email="g3d_premium@example.com",
        hashed_password=hash_password("testpass123"),
        role=UserRole.PREMIUM,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def g3d_premium_headers(g3d_premium_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(g3d_premium_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}

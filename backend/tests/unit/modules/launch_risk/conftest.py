"""Fixtures for Launch Risk module tests."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.security import create_access_token
from backend.shared.cache import RedisCache
from backend.tests.conftest import HASHED_TEST_PASSWORD

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


@pytest.fixture
def lr_app(test_engine: AsyncEngine, _truncate_tables: None) -> FastAPI:
    """App with LaunchRiskModule registered and deps overridden."""
    from backend.core.deps import get_cache, get_db
    from backend.core.exceptions import install_exception_handlers
    from backend.core.module_registry import ModuleRegistry
    from backend.modules.launch_risk import LaunchRiskModule

    fresh_registry = ModuleRegistry()
    fresh_registry.register(LaunchRiskModule())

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
async def lr_client(lr_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=lr_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def lr_auth_headers(test_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(test_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def premium_user(test_session: AsyncSession) -> User:
    """Create a PREMIUM user in the DB."""
    user = User(
        email="premium@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.PREMIUM,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def lr_premium_headers(premium_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(premium_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def admin_user(test_session: AsyncSession) -> User:
    """Create an ADMIN user in the DB."""
    user = User(
        email="admin@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.ADMIN,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def lr_admin_headers(admin_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(admin_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _no_bootstrap():
    """Prevent bootstrap from making real HTTP calls during tests."""
    with (
        patch(
            "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
            new_callable=AsyncMock,
        ),
        patch(
            "backend.shared.data_sources.satellite_repository.SatelliteRepository.count",
            new_callable=AsyncMock,
            return_value=1000,
        ),
    ):
        yield

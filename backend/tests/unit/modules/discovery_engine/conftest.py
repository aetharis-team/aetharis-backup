"""Fixtures for Discovery Engine module tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.security import create_access_token
from backend.modules.discovery_engine.models import DiscoveryRule
from backend.shared.cache import RedisCache
from backend.tests.conftest import HASHED_TEST_PASSWORD


@pytest.fixture
def de_app(test_engine: AsyncEngine, _truncate_tables: None) -> FastAPI:
    """App with DiscoveryEngineModule registered and deps overridden."""
    from backend.core.deps import get_cache, get_db
    from backend.core.exceptions import install_exception_handlers
    from backend.core.module_registry import ModuleRegistry
    from backend.modules.discovery_engine import DiscoveryEngineModule

    fresh_registry = ModuleRegistry()
    fresh_registry.register(DiscoveryEngineModule())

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

    from backend.shared.llm.client import get_lms_client, get_on_client_lost

    async def override_get_lms_client():
        return None

    def override_get_on_client_lost():
        return lambda: None

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache
    app.dependency_overrides[get_lms_client] = override_get_lms_client
    app.dependency_overrides[get_on_client_lost] = override_get_on_client_lost

    return app


@pytest.fixture
async def de_client(de_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=de_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def de_auth_headers(test_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(test_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def de_admin_user(test_session: AsyncSession) -> User:
    """Create an ADMIN user in the DB."""
    user = User(
        email="de_admin@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.ADMIN,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def de_admin_headers(de_admin_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(de_admin_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def db_rule(test_session: AsyncSession) -> DiscoveryRule:
    """Create a rule in DB for POI FK references."""
    rule = DiscoveryRule(name="test_rule", conditions=[], priority="medium")
    test_session.add(rule)
    await test_session.commit()
    await test_session.refresh(rule)
    return rule

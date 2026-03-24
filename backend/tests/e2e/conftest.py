"""E2E test configuration -- full app via ASGI in-process."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

# Force all module models into Base.metadata so test_engine.create_all covers them.
import backend.core.pipeline_models
import backend.modules.cosmic_queries.models
import backend.modules.discovery_engine.models
import backend.modules.globe_3d.models
import backend.modules.launch_risk.models
import backend.shared.data_sources.models
import backend.shared.formula_models  # noqa: F401
from backend.core.config import get_settings
from backend.core.database import Base
from backend.core.models import User, UserRole
from backend.core.security import create_access_token
from backend.shared.cache import RedisCache
from backend.tests.conftest import HASHED_TEST_PASSWORD

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable


# ---------------------------------------------------------------------------
# App fixture (module-scoped for speed -- 1 create_app per test file)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def e2e_app(test_engine: AsyncEngine) -> AsyncGenerator[FastAPI, None]:
    """Full Aetharis app with DB override and no real bootstrap.

    Cache override is applied per-function via _apply_cache_override to avoid
    FakeRedis event-loop binding issues (FakeRedis creates asyncio Queues
    bound to the loop at creation time).
    """
    from backend.core.deps import get_db
    from backend.main import create_app

    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    # Disable slowapi global middleware
    if hasattr(app.state, "limiter") and app.state.limiter is not None:
        app.state.limiter.enabled = False

    yield app

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# No-bootstrap (module-scoped, autouse) -- prevent real HTTP calls
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True, scope="module")
def _no_bootstrap():
    """Prevent bootstrap from making real HTTP calls during E2E tests."""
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
        patch(
            "backend.shared.data_sources.satellite_repository.SatelliteRepository.exists_by_norad_id",
            new_callable=AsyncMock,
            return_value=True,
        ),
    ):
        yield


@pytest.fixture(autouse=True, scope="module")
def _no_rate_limit():
    """Disable per-route rate limiting and usage quota for E2E tests.

    Patches the FixedWindowRateLimiter.hit to always return True (no rate limit)
    and UsageTracker.check_and_increment to always allow (no quota enforcement).
    """
    with (
        patch("limits.strategies.FixedWindowRateLimiter.hit", return_value=True),
        patch(
            "backend.core.usage.UsageTracker.check_and_increment",
            new_callable=AsyncMock,
            return_value=True,
        ),
        patch(
            "backend.core.usage.UsageTracker.increment",
            new_callable=AsyncMock,
        ),
    ):
        yield


# ---------------------------------------------------------------------------
# Per-function FakeRedis + cache override (avoids event-loop binding issues)
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
async def _apply_cache_override(e2e_app: FastAPI) -> AsyncGenerator[None, None]:
    """Apply a fresh FakeRedis cache override per test function.

    FakeRedis creates asyncio.Queue objects bound to the current event loop.
    Since tests run with function-scoped loops, we must create a fresh
    FakeRedis for each test to avoid 'bound to a different event loop' errors.
    """
    from backend.core.deps import get_cache

    fake_redis = FakeRedis()
    test_cache = RedisCache(redis=fake_redis, prefix="aetharis")

    async def override_get_cache() -> RedisCache:
        return test_cache

    e2e_app.dependency_overrides[get_cache] = override_get_cache
    yield
    del e2e_app.dependency_overrides[get_cache]
    await fake_redis.aclose()


# ---------------------------------------------------------------------------
# Client fixture (function-scoped)
# ---------------------------------------------------------------------------


@pytest.fixture
async def e2e_client(e2e_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """httpx AsyncClient against the full E2E app."""
    transport = ASGITransport(app=e2e_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# ---------------------------------------------------------------------------
# Table truncation (function-scoped, autouse)
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
async def _truncate_tables(test_engine: AsyncEngine) -> AsyncGenerator[None, None]:
    """Truncate all tables before each test for data isolation.

    Queries actual existing tables to avoid errors from models registered
    in Base.metadata but not yet created (e.g. pipeline_runs in standalone tests).
    """
    async with test_engine.begin() as conn:
        result = await conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        existing = {row[0] for row in result.fetchall()}
        to_truncate = [f'"{t.name}"' for t in Base.metadata.sorted_tables if t.name in existing]
        if to_truncate:
            await conn.execute(
                text(f"TRUNCATE TABLE {', '.join(to_truncate)} RESTART IDENTITY CASCADE")
            )
    yield


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

_settings = get_settings()


def _mint_token(email: str, role: str = UserRole.USER) -> str:
    """Create a JWT access token with role claim for tier enforcement."""
    return create_access_token(email, _settings.secret_key, role=role)


async def _create_user(
    engine: AsyncEngine,
    email: str,
    role: str = UserRole.USER,
) -> User:
    """Insert a user directly into the DB and return the ORM instance."""
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as session:
        user = User(email=email, hashed_password=HASHED_TEST_PASSWORD, role=role)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


@pytest.fixture
async def user_headers(test_engine: AsyncEngine) -> dict[str, str]:
    """Create a FREE-tier user and return Bearer headers."""
    user = await _create_user(test_engine, "e2e_user@e2e-test.com")
    token = _mint_token(user.email, UserRole.USER)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def premium_headers(test_engine: AsyncEngine) -> dict[str, str]:
    """Create a PREMIUM user and return Bearer headers."""
    user = await _create_user(test_engine, "e2e_premium@e2e-test.com", UserRole.PREMIUM)
    token = _mint_token(user.email, UserRole.PREMIUM)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def admin_headers(test_engine: AsyncEngine) -> dict[str, str]:
    """Create an ADMIN user and return Bearer headers."""
    user = await _create_user(test_engine, "e2e_admin@e2e-test.com", UserRole.ADMIN)
    token = _mint_token(user.email, UserRole.ADMIN)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def make_user(test_engine: AsyncEngine) -> Callable:
    """Factory: create users on demand.

    Usage: user = await make_user("custom@e2e-test.com", role=UserRole.PREMIUM)
    """

    async def _factory(
        email: str = "factory_user@e2e-test.com",
        role: str = UserRole.USER,
    ) -> tuple[User, dict[str, str]]:
        user = await _create_user(test_engine, email, role)
        token = _mint_token(user.email, role)
        headers = {"Authorization": f"Bearer {token}"}
        return user, headers

    return _factory

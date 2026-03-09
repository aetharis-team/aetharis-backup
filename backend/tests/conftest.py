"""Root test configuration for Aetharis."""

from collections.abc import AsyncGenerator

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.core.database import Base
from backend.core.models import User
from backend.core.security import hash_password
from backend.shared.cache import RedisCache


@pytest.fixture
def anyio_backend() -> str:
    """Use asyncio as the async backend."""
    return "asyncio"


@pytest.fixture
async def test_engine():
    """SQLite async in-memory engine with all tables created.

    [WARN] SQLite limitations vs production PostgreSQL (issue #23):
    - Foreign key constraints are NOT enforced (PRAGMA foreign_keys is off by default)
    - Partial indexes (CREATE INDEX ... WHERE ...) are not supported
    - ON CONFLICT DO UPDATE (upsert) syntax differs
    - No support for advisory locks or SKIP LOCKED
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def test_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Async session bound to the test engine."""
    maker = async_sessionmaker(test_engine, expire_on_commit=False)
    async with maker() as session:
        yield session


@pytest.fixture
async def test_app(
    test_engine: AsyncEngine, fake_redis: FakeRedis
) -> AsyncGenerator[FastAPI, None]:
    """FastAPI app with DB and cache dependencies overridden for testing."""
    from backend.core.deps import get_cache, get_db
    from backend.main import create_app

    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    test_cache = RedisCache(redis=fake_redis, prefix="aetharis")

    async def override_get_cache() -> RedisCache:
        return test_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache
    yield app
    app.dependency_overrides.clear()


@pytest.fixture
async def test_client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """httpx AsyncClient for testing FastAPI endpoints."""
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def fake_redis():
    """In-memory Redis for testing."""
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    """RedisCache backed by fakeredis."""
    return RedisCache(redis=fake_redis, prefix="aetharis")


@pytest.fixture
async def test_user(test_session: AsyncSession) -> User:
    """Create a standard test user in the DB."""
    user = User(
        email="testuser@example.com",
        hashed_password=hash_password("testpass123"),
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user

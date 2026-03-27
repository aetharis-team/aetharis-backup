"""Root test configuration for Aetharis."""

import gc
import os
import uuid
from collections.abc import AsyncGenerator, Callable, Generator

import pytest
import pytest_asyncio
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool
from testcontainers.postgres import PostgresContainer

import backend.core.pipeline_models  # register models before create_all
import backend.modules.cosmic_queries.models
import backend.modules.discovery_engine.models
import backend.modules.globe_3d.models
import backend.modules.launch_risk.models
import backend.shared.data_sources.models  # noqa: F401
from backend.core.database import Base
from backend.core.models import User
from backend.shared.cache import RedisCache

# Pre-computed bcrypt hash of "testpass123" -- avoids ~200ms per call in fixtures.
# Do NOT use in test_security.py which tests hash_password() itself.
HASHED_TEST_PASSWORD = "$2b$12$a31Lf9c6r9H7yhXfSUVSO.gySG4kXZ.cW52O83cHfKm2cf5Nwzmqa"


@pytest.fixture(autouse=True, scope="module")
def _gc_collect() -> Generator[None, None, None]:
    """Force garbage collection between test modules to limit memory pressure."""
    yield
    gc.collect()


@pytest.fixture
def anyio_backend() -> str:
    """Use asyncio as the async backend."""
    return "asyncio"


@pytest.fixture(scope="session")
def _pg_database_url() -> Generator[str, None, None]:
    """Session-scoped sync fixture: resolves the PostgreSQL URL for the test run.

    Uses TEST_DATABASE_URL env var if set (e.g. CI pointing at an existing PG instance),
    otherwise starts a Postgres container via testcontainers (requires Docker).
    """
    env_url = os.environ.get("TEST_DATABASE_URL")
    if env_url:
        yield env_url
        return
    with PostgresContainer("postgres:16-alpine") as container:
        yield container.get_connection_url(driver="asyncpg")


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def test_engine(_pg_database_url: str) -> AsyncGenerator[AsyncEngine, None]:
    """Module-scoped async engine backed by PostgreSQL.

    Uses NullPool to avoid connection pooling across event loops. asyncpg binds
    protocol Futures to the event loop at connection time; with NullPool each
    operation creates a fresh connection in the current loop, preventing the
    'Future attached to a different loop' error when anyio tests (Starlette
    middleware) interact with connections established in pytest-asyncio fixtures.

    Created once per test module; tables are set up on first use (idempotent).
    Per-test data isolation is handled by the _truncate_tables fixture.
    """
    engine = create_async_engine(_pg_database_url, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def _truncate_tables(test_engine: AsyncEngine) -> AsyncGenerator[None, None]:
    """Truncate all tables before each test for data isolation.

    Requested by test_session (and transitively by test_app/test_client) so it
    runs before every DB-using test without affecting pure-mock modules.
    """
    async with test_engine.begin() as conn:
        table_names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
async def test_session(
    test_engine: AsyncEngine, _truncate_tables: None
) -> AsyncGenerator[AsyncSession, None]:
    """Async session bound to the test engine.

    Depends on _truncate_tables to ensure clean state before each test.
    """
    maker = async_sessionmaker(test_engine, expire_on_commit=False)
    async with maker() as session:
        yield session


@pytest.fixture
async def test_app(
    test_engine: AsyncEngine, fake_redis: FakeRedis, _truncate_tables: None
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
async def user_id(test_session: AsyncSession) -> uuid.UUID:
    """Create a single user and return its UUID for FK-constrained tests."""
    user = User(email="fk_test_user@example.com", hashed_password="hash")
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user.id


@pytest.fixture
async def make_user(test_session: AsyncSession) -> Callable:
    """Factory: create users on demand. Returns an async callable.

    Usage: uid = await make_user()  or  uid = await make_user("name@test.com")
    """

    async def _create(email: str | None = None) -> uuid.UUID:
        user_email = email or f"user_{uuid.uuid4().hex[:8]}@test.com"
        user = User(email=user_email, hashed_password="hash")
        test_session.add(user)
        await test_session.commit()
        await test_session.refresh(user)
        return user.id

    return _create


@pytest.fixture
async def test_user(test_session: AsyncSession) -> User:
    """Create a standard test user in the DB."""
    user = User(
        email="testuser@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user

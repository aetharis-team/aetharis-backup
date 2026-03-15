"""Tests for GET /api/v1/status/summary."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.models import User, UserRole
from backend.core.security import create_access_token, hash_password
from backend.shared.cache import RedisCache

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

MODULE_PREFIX = "/api/v1/status"


@pytest.fixture
def status_app(test_engine: AsyncEngine) -> FastAPI:
    from backend.api.v1.status import router as status_router
    from backend.core.deps import get_cache, get_db
    from backend.core.exceptions import install_exception_handlers

    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(status_router, prefix="/api/v1")

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    test_cache = RedisCache(redis=FakeRedis(), prefix="test")

    async def override_get_cache() -> RedisCache:
        return test_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache

    # No LMS client by default
    app.state.lms_client = None

    return app


@pytest.fixture
async def status_client(status_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=status_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def regular_user(test_session: AsyncSession) -> User:
    user = User(
        email="user@example.com",
        hashed_password=hash_password("testpass123"),
        role=UserRole.USER,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


def _token(user: User) -> str:
    from backend.core.config import get_settings

    return create_access_token(user.email, get_settings().secret_key)


# ---------------------------------------------------------------------------
# Auth checks
# ---------------------------------------------------------------------------


@pytest.mark.anyio
async def test_summary_unauthenticated_returns_401(status_client: AsyncClient) -> None:
    resp = await status_client.get(f"{MODULE_PREFIX}/summary")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Success path
# ---------------------------------------------------------------------------


@pytest.mark.anyio
async def test_summary_authenticated_returns_200(
    status_client: AsyncClient, regular_user: User
) -> None:
    with (
        patch(
            "backend.api.v1.status.HealthService.readiness", new_callable=AsyncMock
        ) as mock_health,
        patch(
            "backend.api.v1.status.DataSourceHealthChecker.check_all", new_callable=AsyncMock
        ) as mock_sources,
    ):
        mock_health.return_value = {"status": "ok", "db": True, "redis": True}
        mock_sources.return_value = []

        resp = await status_client.get(
            f"{MODULE_PREFIX}/summary",
            headers={"Authorization": f"Bearer {_token(regular_user)}"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["api"] is True
    assert data["database"] is True
    assert data["redis"] is True
    assert data["llm"] == {"available": False, "model": None}
    assert data["sources"] == []


@pytest.mark.anyio
async def test_summary_includes_source_statuses(
    status_client: AsyncClient, regular_user: User
) -> None:
    from datetime import UTC, datetime

    from backend.shared.data_sources.health import HealthStatus

    fake_statuses = [
        HealthStatus(
            source="spacetrack", healthy=True, latency_ms=42.0, last_checked=datetime.now(UTC)
        ),
        HealthStatus(
            source="celestrak",
            healthy=False,
            latency_ms=None,
            last_checked=datetime.now(UTC),
            error="timeout",
        ),
    ]

    with (
        patch(
            "backend.api.v1.status.HealthService.readiness", new_callable=AsyncMock
        ) as mock_health,
        patch(
            "backend.api.v1.status.DataSourceHealthChecker.check_all", new_callable=AsyncMock
        ) as mock_sources,
    ):
        mock_health.return_value = {"status": "ok", "db": True, "redis": True}
        mock_sources.return_value = fake_statuses

        resp = await status_client.get(
            f"{MODULE_PREFIX}/summary",
            headers={"Authorization": f"Bearer {_token(regular_user)}"},
        )

    assert resp.status_code == 200
    data = resp.json()
    sources = data["sources"]
    assert len(sources) == 2
    # latency and error must NOT be exposed
    for s in sources:
        assert "latency_ms" not in s
        assert "error" not in s
    assert sources[0] == {"name": "spacetrack", "healthy": True}
    assert sources[1] == {"name": "celestrak", "healthy": False}


@pytest.mark.anyio
async def test_summary_degraded_db(status_client: AsyncClient, regular_user: User) -> None:
    with (
        patch(
            "backend.api.v1.status.HealthService.readiness", new_callable=AsyncMock
        ) as mock_health,
        patch(
            "backend.api.v1.status.DataSourceHealthChecker.check_all", new_callable=AsyncMock
        ) as mock_sources,
    ):
        mock_health.return_value = {"status": "degraded", "db": False, "redis": True}
        mock_sources.return_value = []

        resp = await status_client.get(
            f"{MODULE_PREFIX}/summary",
            headers={"Authorization": f"Bearer {_token(regular_user)}"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["database"] is False
    assert data["redis"] is True

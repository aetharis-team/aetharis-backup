"""Tests for admin pipeline, health, and cache endpoints (6b.4)."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.pipeline_models import PipelineRun, PipelineStatus
from backend.core.security import create_access_token
from backend.shared.cache import RedisCache
from backend.tests.conftest import HASHED_TEST_PASSWORD

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

MODULE_PREFIX = "/api/v1/admin"


@pytest.fixture
def admin_pipeline_app(test_engine: AsyncEngine, _truncate_tables: None) -> FastAPI:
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

    test_redis = FakeRedis()
    test_cache = RedisCache(redis=test_redis, prefix="test")

    async def override_get_cache():
        return test_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache

    return app


@pytest.fixture
async def pipeline_client(admin_pipeline_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=admin_pipeline_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def admin_user_pipe(test_session: AsyncSession) -> User:
    user = User(
        email="pipeadmin@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.ADMIN,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
async def regular_user_pipe(test_session: AsyncSession) -> User:
    user = User(
        email="pipeuser@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.USER,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def admin_pipe_headers(admin_user_pipe: User) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(admin_user_pipe.email, settings.secret_key, role="admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def regular_pipe_headers(regular_user_pipe: User) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(regular_user_pipe.email, settings.secret_key, role="user")
    return {"Authorization": f"Bearer {token}"}


# -- Pipeline status -----------------------------------------------------------


class TestPipelineStatus:
    async def test_admin_200_no_scheduler(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe
    ):
        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/status", headers=admin_pipe_headers
        )
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_admin_200_with_scheduler(
        self,
        admin_pipeline_app: FastAPI,
        pipeline_client: AsyncClient,
        admin_pipe_headers,
        admin_user_pipe,
    ):
        mock_scheduler = MagicMock()
        mock_scheduler.get_jobs_info.return_value = [
            {"job_id": "refresh_satellites", "name": "TLE", "next_run_time": "2026-02-15T12:00:00"},
        ]
        admin_pipeline_app.state.scheduler = mock_scheduler

        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/status", headers=admin_pipe_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["job_id"] == "refresh_satellites"

    async def test_non_admin_403(
        self, pipeline_client: AsyncClient, regular_pipe_headers, regular_user_pipe
    ):
        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/status", headers=regular_pipe_headers
        )
        assert resp.status_code == 403


# -- Pipeline history ----------------------------------------------------------


class TestPipelineHistory:
    async def test_admin_200_empty(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe
    ):
        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/history", headers=admin_pipe_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["runs"] == []
        assert data["total"] == 0

    async def test_admin_200_with_runs(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe, test_session
    ):
        run = PipelineRun(source="tle", status=PipelineStatus.SUCCESS, triggered_by="scheduler")
        test_session.add(run)
        await test_session.commit()

        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/history", headers=admin_pipe_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["runs"][0]["source"] == "tle"

    async def test_filter_by_source(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe, test_session
    ):
        run1 = PipelineRun(source="tle", status=PipelineStatus.SUCCESS, triggered_by="scheduler")
        run2 = PipelineRun(source="vizier", status=PipelineStatus.SUCCESS, triggered_by="scheduler")
        test_session.add_all([run1, run2])
        await test_session.commit()

        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/history?source=tle", headers=admin_pipe_headers
        )
        data = resp.json()
        assert data["total"] == 1
        assert all(r["source"] == "tle" for r in data["runs"])

    async def test_pagination(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe, test_session
    ):
        for _ in range(5):
            test_session.add(
                PipelineRun(source="tle", status=PipelineStatus.SUCCESS, triggered_by="scheduler")
            )
        await test_session.commit()

        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/history?limit=2&offset=0", headers=admin_pipe_headers
        )
        data = resp.json()
        assert len(data["runs"]) == 2
        assert data["total"] == 5

    async def test_non_admin_403(
        self, pipeline_client: AsyncClient, regular_pipe_headers, regular_user_pipe
    ):
        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/pipeline/history", headers=regular_pipe_headers
        )
        assert resp.status_code == 403


# -- Pipeline trigger ----------------------------------------------------------


class TestPipelineTrigger:
    async def test_trigger_success(
        self,
        admin_pipeline_app: FastAPI,
        pipeline_client: AsyncClient,
        admin_pipe_headers,
        admin_user_pipe,
    ):
        mock_run = MagicMock(spec=PipelineRun)
        mock_run.id = "00000000-0000-0000-0000-000000000001"
        mock_run.source = "tle"
        mock_run.status = PipelineStatus.SUCCESS
        mock_run.started_at = "2026-02-15T00:00:00+00:00"
        mock_run.finished_at = "2026-02-15T00:01:00+00:00"
        mock_run.records_fetched = 100
        mock_run.error_message = None
        mock_run.triggered_by = f"admin:{admin_user_pipe.email}"

        mock_scheduler = AsyncMock()
        mock_scheduler.run_job_now.return_value = mock_run
        admin_pipeline_app.state.scheduler = mock_scheduler

        resp = await pipeline_client.post(
            f"{MODULE_PREFIX}/pipeline/trigger/refresh_satellites", headers=admin_pipe_headers
        )
        assert resp.status_code == 200
        assert resp.json()["source"] == "tle"

    async def test_trigger_invalid_job_404(
        self,
        admin_pipeline_app: FastAPI,
        pipeline_client: AsyncClient,
        admin_pipe_headers,
        admin_user_pipe,
    ):
        mock_scheduler = AsyncMock()
        mock_scheduler.run_job_now.side_effect = ValueError("Unknown job")
        admin_pipeline_app.state.scheduler = mock_scheduler

        resp = await pipeline_client.post(
            f"{MODULE_PREFIX}/pipeline/trigger/nonexistent", headers=admin_pipe_headers
        )
        assert resp.status_code == 404

    async def test_trigger_no_scheduler_503(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe
    ):
        resp = await pipeline_client.post(
            f"{MODULE_PREFIX}/pipeline/trigger/refresh_satellites", headers=admin_pipe_headers
        )
        assert resp.status_code == 503

    async def test_non_admin_403(
        self, pipeline_client: AsyncClient, regular_pipe_headers, regular_user_pipe
    ):
        resp = await pipeline_client.post(
            f"{MODULE_PREFIX}/pipeline/trigger/refresh_satellites", headers=regular_pipe_headers
        )
        assert resp.status_code == 403


# -- Health sources ------------------------------------------------------------


class TestHealthSources:
    @patch("backend.api.v1.admin.DataSourceHealthChecker")
    async def test_admin_200(
        self, mock_checker_cls, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe
    ):
        from datetime import UTC, datetime

        mock_checker = AsyncMock()
        mock_checker.check_all.return_value = [
            MagicMock(
                source="spacetrack",
                healthy=True,
                latency_ms=42.0,
                last_checked=datetime.now(UTC),
                error=None,
            ),
            MagicMock(
                source="celestrak",
                healthy=True,
                latency_ms=30.0,
                last_checked=datetime.now(UTC),
                error=None,
            ),
            MagicMock(
                source="vizier",
                healthy=False,
                latency_ms=None,
                last_checked=datetime.now(UTC),
                error="timeout",
            ),
        ]
        mock_checker_cls.return_value = mock_checker

        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/health/sources", headers=admin_pipe_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3
        sources = {d["source"] for d in data}
        assert sources == {"spacetrack", "celestrak", "vizier"}

    async def test_non_admin_403(
        self, pipeline_client: AsyncClient, regular_pipe_headers, regular_user_pipe
    ):
        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/health/sources", headers=regular_pipe_headers
        )
        assert resp.status_code == 403


# -- Cache stats ---------------------------------------------------------------


class TestCacheStats:
    async def test_admin_200(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe
    ):
        resp = await pipeline_client.get(f"{MODULE_PREFIX}/cache/stats", headers=admin_pipe_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "hits" in data
        assert "misses" in data
        assert "sets" in data
        assert "key_count" in data

    async def test_non_admin_403(
        self, pipeline_client: AsyncClient, regular_pipe_headers, regular_user_pipe
    ):
        resp = await pipeline_client.get(
            f"{MODULE_PREFIX}/cache/stats", headers=regular_pipe_headers
        )
        assert resp.status_code == 403


# -- Cache clear ---------------------------------------------------------------


class TestCacheClear:
    async def test_admin_204(
        self, pipeline_client: AsyncClient, admin_pipe_headers, admin_user_pipe
    ):
        resp = await pipeline_client.post(
            f"{MODULE_PREFIX}/cache/clear/spacetrack", headers=admin_pipe_headers
        )
        assert resp.status_code == 204

    async def test_non_admin_403(
        self, pipeline_client: AsyncClient, regular_pipe_headers, regular_user_pipe
    ):
        resp = await pipeline_client.post(
            f"{MODULE_PREFIX}/cache/clear/spacetrack", headers=regular_pipe_headers
        )
        assert resp.status_code == 403

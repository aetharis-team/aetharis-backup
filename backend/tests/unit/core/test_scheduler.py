"""Tests for backend.core.scheduler -- TDD: written before implementation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.core.config import Settings
from backend.core.database import Base
from backend.core.pipeline_models import PipelineRun, PipelineStatus
from backend.core.scheduler import (
    JOB_REFRESH_TLE,
    JOB_REFRESH_VIZIER,
    VALID_JOBS,
    PipelineScheduler,
)
from backend.shared.cache import RedisCache


@pytest.fixture
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="test")


@pytest.fixture
def settings() -> Settings:
    return Settings(
        scheduler_enabled=True,
        tle_refresh_interval_hours=6,
        vizier_refresh_interval_hours=168,
    )


@pytest.fixture
def scheduler(cache, session_factory, settings) -> PipelineScheduler:
    return PipelineScheduler(
        cache=cache,
        db_session_factory=session_factory,
        settings=settings,
    )


class TestSchedulerInit:
    def test_default_config(self) -> None:
        s = Settings()
        assert s.scheduler_enabled is False
        assert s.tle_refresh_interval_hours == 6
        assert s.vizier_refresh_interval_hours == 168

    def test_valid_jobs(self) -> None:
        assert JOB_REFRESH_TLE in VALID_JOBS
        assert JOB_REFRESH_VIZIER in VALID_JOBS

    def test_scheduler_disabled(self) -> None:
        s = Settings(scheduler_enabled=False)
        assert s.scheduler_enabled is False


class TestSchedulerLifecycle:
    async def test_start_creates_scheduler(self, scheduler: PipelineScheduler) -> None:
        scheduler.start()
        assert scheduler._scheduler is not None
        jobs = scheduler._scheduler.get_jobs()
        job_ids = {j.id for j in jobs}
        assert JOB_REFRESH_TLE in job_ids
        assert JOB_REFRESH_VIZIER in job_ids
        scheduler.stop()

    def test_stop_without_start(self, scheduler: PipelineScheduler) -> None:
        # Should not raise
        scheduler.stop()

    async def test_get_jobs_info(self, scheduler: PipelineScheduler) -> None:
        scheduler.start()
        info = scheduler.get_jobs_info()
        assert len(info) == 3
        job_ids = {j["job_id"] for j in info}
        assert JOB_REFRESH_TLE in job_ids
        assert JOB_REFRESH_VIZIER in job_ids
        scheduler.stop()

    def test_get_jobs_info_no_scheduler(self, scheduler: PipelineScheduler) -> None:
        assert scheduler.get_jobs_info() == []


class TestRefreshTLE:
    @patch("backend.core.scheduler.fetch_all_categories", new_callable=AsyncMock)
    @patch("backend.core.scheduler.SpaceTrackClient")
    async def test_success(
        self, mock_st_cls, mock_celestrak, scheduler: PipelineScheduler, session_factory
    ) -> None:
        # Mock SpaceTrack
        mock_client = AsyncMock()
        mock_client.fetch_all_objects.return_value = [MagicMock()] * 5
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        # Mock Celestrak
        mock_celestrak.return_value = [MagicMock()] * 3

        run = await scheduler.refresh_tle()

        assert run.status == PipelineStatus.SUCCESS
        assert run.records_fetched == 8
        assert run.finished_at is not None

    @patch("backend.core.scheduler.fetch_all_categories", new_callable=AsyncMock)
    @patch("backend.core.scheduler.SpaceTrackClient")
    async def test_partial_failure(
        self, mock_st_cls, mock_celestrak, scheduler: PipelineScheduler
    ) -> None:
        mock_client = AsyncMock()
        mock_client.fetch_all_objects.side_effect = Exception("auth failed")
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_celestrak.return_value = [MagicMock()] * 10

        run = await scheduler.refresh_tle()
        # Partial failure: SpaceTrack fails but Celestrak succeeds
        assert run.status == PipelineStatus.SUCCESS
        assert run.records_fetched == 10

    async def test_triggered_by_default(self, scheduler: PipelineScheduler) -> None:
        with (
            patch("backend.core.scheduler.SpaceTrackClient") as mock_st_cls,
            patch(
                "backend.core.scheduler.fetch_all_categories", new_callable=AsyncMock
            ) as mock_cel,
        ):
            mock_client = AsyncMock()
            mock_client.fetch_all_objects.return_value = []
            mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_cel.return_value = []

            run = await scheduler.refresh_tle()
            assert run.triggered_by == "scheduler"

    async def test_triggered_by_admin(self, scheduler: PipelineScheduler) -> None:
        with (
            patch("backend.core.scheduler.SpaceTrackClient") as mock_st_cls,
            patch(
                "backend.core.scheduler.fetch_all_categories", new_callable=AsyncMock
            ) as mock_cel,
        ):
            mock_client = AsyncMock()
            mock_client.fetch_all_objects.return_value = []
            mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_cel.return_value = []

            run = await scheduler.refresh_tle(triggered_by="admin:admin@test.com")
            assert run.triggered_by == "admin:admin@test.com"


class TestRefreshVizier:
    @patch("backend.core.scheduler.VizierSource")
    @patch("backend.core.scheduler.CATALOGS", {"gaia": "I/355/gaiadr3"})
    async def test_success(self, mock_vizier_cls, scheduler: PipelineScheduler) -> None:
        mock_source = AsyncMock()
        mock_source.query_catalog.return_value = [{"data": "row"}] * 5
        mock_vizier_cls.return_value = mock_source

        run = await scheduler.refresh_vizier()
        assert run.status == PipelineStatus.SUCCESS
        assert run.records_fetched == 5

    @patch("backend.core.scheduler.VizierSource")
    @patch("backend.core.scheduler.CATALOGS", {"gaia": "I/355/gaiadr3"})
    async def test_catalog_failure(self, mock_vizier_cls, scheduler: PipelineScheduler) -> None:
        mock_source = AsyncMock()
        mock_source.query_catalog.side_effect = Exception("timeout")
        mock_vizier_cls.return_value = mock_source

        run = await scheduler.refresh_vizier()
        # Individual catalog failure doesn't fail the whole run
        assert run.status == PipelineStatus.SUCCESS
        assert run.records_fetched == 0


class TestRunJobNow:
    async def test_invalid_job_id(self, scheduler: PipelineScheduler) -> None:
        with pytest.raises(ValueError, match="Unknown job"):
            await scheduler.run_job_now("nonexistent", triggered_by="admin:test")

    async def test_tle_job(self, scheduler: PipelineScheduler) -> None:
        with (
            patch("backend.core.scheduler.SpaceTrackClient") as mock_st_cls,
            patch(
                "backend.core.scheduler.fetch_all_categories", new_callable=AsyncMock
            ) as mock_cel,
        ):
            mock_client = AsyncMock()
            mock_client.fetch_all_objects.return_value = []
            mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_cel.return_value = []

            run = await scheduler.run_job_now(JOB_REFRESH_TLE, triggered_by="admin:x")
            assert isinstance(run, PipelineRun)
            assert run.triggered_by == "admin:x"

    async def test_vizier_job(self, scheduler: PipelineScheduler) -> None:
        with (
            patch("backend.core.scheduler.VizierSource") as mock_cls,
            patch("backend.core.scheduler.CATALOGS", {}),
        ):
            mock_cls.return_value = AsyncMock()
            run = await scheduler.run_job_now(JOB_REFRESH_VIZIER, triggered_by="admin:y")
            assert isinstance(run, PipelineRun)
            assert run.source == "vizier"


class TestRegressionF146:
    """F-146: commit in except block must not mask original exception."""

    async def test_tle_refresh_survives_db_failure_in_except(
        self, cache: RedisCache, settings: Settings
    ) -> None:
        """If DB commit fails in the except block, the original error
        must still be logged and the method must not raise."""
        mock_session = AsyncMock()
        # First commit (insert run) succeeds, second (update status) raises
        commit_count = 0

        async def _commit_side_effect() -> None:
            nonlocal commit_count
            commit_count += 1
            if commit_count == 1:
                return None  # initial insert OK
            raise Exception("simulated DB down")

        mock_session.commit = AsyncMock(side_effect=_commit_side_effect)
        mock_session.add = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)

        scheduler = PipelineScheduler(
            cache=cache,
            db_session_factory=lambda: mock_session,
            settings=settings,
        )

        with (
            patch("backend.core.scheduler.SpaceTrackClient") as mock_st_cls,
            patch(
                "backend.core.scheduler.fetch_all_categories", new_callable=AsyncMock
            ) as mock_cel,
        ):
            mock_client = AsyncMock()
            mock_client.fetch_all_objects.side_effect = Exception("SpaceTrack auth failure")
            mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_cel.side_effect = Exception("Celestrak down")

            # Should not raise even though both data sources AND the error commit fail
            run = await scheduler.refresh_tle()

        assert run.status == PipelineStatus.FAILED
        mock_session.__aexit__.assert_called_once()

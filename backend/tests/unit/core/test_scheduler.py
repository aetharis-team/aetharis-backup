"""Tests for backend.core.scheduler -- TDD: written before implementation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from backend.core.config import Settings
from backend.core.pipeline_models import PipelineRun, PipelineStatus
from backend.core.scheduler import (
    JOB_REFRESH_SATELLITES,
    VALID_JOBS,
    PipelineScheduler,
)
from backend.shared.cache import RedisCache


@pytest.fixture
def session_factory(test_engine: AsyncEngine, _truncate_tables: None):
    return async_sessionmaker(test_engine, expire_on_commit=False)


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
        satellite_sync_interval_hours=2,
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
        assert s.scheduler_enabled is True
        assert s.satellite_sync_interval_hours == 2

    def test_valid_jobs(self) -> None:
        assert JOB_REFRESH_SATELLITES in VALID_JOBS
        assert "refresh_vizier" not in VALID_JOBS

    def test_scheduler_disabled(self) -> None:
        s = Settings(scheduler_enabled=False)
        assert s.scheduler_enabled is False


class TestSchedulerLifecycle:
    async def test_start_creates_scheduler(self, scheduler: PipelineScheduler) -> None:
        scheduler.start()
        assert scheduler._scheduler is not None
        jobs = scheduler._scheduler.get_jobs()
        job_ids = {j.id for j in jobs}
        assert JOB_REFRESH_SATELLITES in job_ids
        assert "refresh_vizier" not in job_ids
        scheduler.stop()

    def test_stop_without_start(self, scheduler: PipelineScheduler) -> None:
        # Should not raise
        scheduler.stop()

    async def test_get_jobs_info(self, scheduler: PipelineScheduler) -> None:
        scheduler.start()
        info = scheduler.get_jobs_info()
        assert len(info) == 2
        job_ids = {j["job_id"] for j in info}
        assert JOB_REFRESH_SATELLITES in job_ids
        scheduler.stop()

    def test_get_jobs_info_no_scheduler(self, scheduler: PipelineScheduler) -> None:
        assert scheduler.get_jobs_info() == []

    async def test_refresh_satellites_job_config(self, scheduler: PipelineScheduler) -> None:
        scheduler.start()
        assert scheduler._scheduler is not None
        job = scheduler._scheduler.get_job(JOB_REFRESH_SATELLITES)
        assert job is not None
        assert job.misfire_grace_time == 600
        assert job.coalesce is True
        assert job.max_instances == 1
        scheduler.stop()

    async def test_purge_job_config(self, scheduler: PipelineScheduler) -> None:
        scheduler.start()
        assert scheduler._scheduler is not None
        job = scheduler._scheduler.get_job("purge_deleted_users")
        assert job is not None
        assert job.misfire_grace_time == 3600
        assert job.coalesce is True
        assert job.max_instances == 1
        scheduler.stop()


class TestRefreshSatellites:
    @patch("backend.core.scheduler.SatelliteSyncService")
    async def test_success(self, mock_sync_cls, scheduler: PipelineScheduler) -> None:
        mock_sync = AsyncMock()
        mock_sync.sync_all.return_value = (150, [])
        mock_sync_cls.return_value = mock_sync

        run = await scheduler.refresh_satellites()

        assert run.status == PipelineStatus.SUCCESS
        assert run.records_fetched == 150
        assert run.finished_at is not None
        mock_sync.sync_all.assert_awaited_once()

    @patch("backend.core.scheduler.SatelliteSyncService")
    async def test_partial_failure(self, mock_sync_cls, scheduler: PipelineScheduler) -> None:
        mock_sync = AsyncMock()
        mock_sync.sync_all.return_value = (100, ["SpaceTrack sync failed: auth"])
        mock_sync_cls.return_value = mock_sync

        run = await scheduler.refresh_satellites()
        assert run.status == PipelineStatus.SUCCESS
        assert run.records_fetched == 100

    @patch("backend.core.scheduler.SatelliteSyncService")
    async def test_all_sources_fail(self, mock_sync_cls, scheduler: PipelineScheduler) -> None:
        mock_sync = AsyncMock()
        mock_sync.sync_all.return_value = (0, ["SpaceTrack down", "CelesTrak down"])
        mock_sync_cls.return_value = mock_sync

        run = await scheduler.refresh_satellites()
        assert run.status == PipelineStatus.FAILED
        assert "SpaceTrack down" in (run.error_message or "")

    @patch("backend.core.scheduler.SatelliteSyncService")
    async def test_triggered_by_default(self, mock_sync_cls, scheduler: PipelineScheduler) -> None:
        mock_sync = AsyncMock()
        mock_sync.sync_all.return_value = (0, [])
        mock_sync_cls.return_value = mock_sync

        run = await scheduler.refresh_satellites()
        assert run.triggered_by == "scheduler"

    @patch("backend.core.scheduler.SatelliteSyncService")
    async def test_triggered_by_admin(self, mock_sync_cls, scheduler: PipelineScheduler) -> None:
        mock_sync = AsyncMock()
        mock_sync.sync_all.return_value = (0, [])
        mock_sync_cls.return_value = mock_sync

        run = await scheduler.refresh_satellites(triggered_by="admin:admin@test.com")
        assert run.triggered_by == "admin:admin@test.com"


class TestRunJobNow:
    async def test_invalid_job_id(self, scheduler: PipelineScheduler) -> None:
        with pytest.raises(ValueError, match="Unknown job"):
            await scheduler.run_job_now("nonexistent", triggered_by="admin:test")

    async def test_vizier_job_rejected(self, scheduler: PipelineScheduler) -> None:
        with pytest.raises(ValueError, match="Unknown job"):
            await scheduler.run_job_now("refresh_vizier", triggered_by="admin:y")

    @patch("backend.core.scheduler.SatelliteSyncService")
    async def test_satellite_job(self, mock_sync_cls, scheduler: PipelineScheduler) -> None:
        mock_sync = AsyncMock()
        mock_sync.sync_all.return_value = (0, [])
        mock_sync_cls.return_value = mock_sync

        run = await scheduler.run_job_now(JOB_REFRESH_SATELLITES, triggered_by="admin:x")
        assert isinstance(run, PipelineRun)
        assert run.triggered_by == "admin:x"


class TestRegressionF146:
    """F-146: commit in except block must not mask original exception."""

    async def test_satellite_refresh_survives_db_failure_in_except(
        self, cache: RedisCache, settings: Settings
    ):
        """If DB commit fails in the except block, the original error
        must still be logged and the method must not raise."""
        mock_session = AsyncMock()
        commit_count = 0

        async def _commit_side_effect():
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

        with patch("backend.core.scheduler.SatelliteSyncService") as mock_sync_cls:
            mock_sync = AsyncMock()
            mock_sync.sync_all.side_effect = Exception("sync crashed")
            mock_sync_cls.return_value = mock_sync

            # Should not raise even though sync AND the error commit fail
            run = await scheduler.refresh_satellites()

        assert run.status == PipelineStatus.FAILED
        mock_session.__aexit__.assert_called_once()

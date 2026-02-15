"""Pipeline scheduler -- periodic TLE and catalog refreshes via APScheduler 3.x."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from backend.core.pipeline_models import PipelineRun, PipelineStatus
from backend.shared.data_sources.celestrak import fetch_all_categories
from backend.shared.data_sources.spacetrack import SpaceTrackClient
from backend.shared.data_sources.vizier import CATALOGS, VizierSource

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.config import Settings
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

JOB_REFRESH_TLE = "refresh_tle"
JOB_REFRESH_VIZIER = "refresh_vizier"

VALID_JOBS = {JOB_REFRESH_TLE, JOB_REFRESH_VIZIER}


class PipelineScheduler:
    """Manage periodic data-pipeline jobs.

    Wraps APScheduler ``AsyncIOScheduler`` and records each execution
    as a :class:`PipelineRun` in the database.
    """

    def __init__(
        self,
        cache: RedisCache,
        db_session_factory: Callable[[], AsyncSession],
        settings: Settings,
    ) -> None:
        self._cache = cache
        self._db_session_factory = db_session_factory
        self._settings = settings
        self._scheduler: AsyncIOScheduler | None = None

    # -- Lifecycle -------------------------------------------------------------

    def start(self) -> None:
        """Create the scheduler and register jobs."""
        self._scheduler = AsyncIOScheduler()

        self._scheduler.add_job(
            self.refresh_tle,
            "interval",
            hours=self._settings.tle_refresh_interval_hours,
            id=JOB_REFRESH_TLE,
            name="Refresh TLE data (SpaceTrack + Celestrak)",
            replace_existing=True,
        )
        self._scheduler.add_job(
            self.refresh_vizier,
            "interval",
            hours=self._settings.vizier_refresh_interval_hours,
            id=JOB_REFRESH_VIZIER,
            name="Refresh VizieR catalog cache",
            replace_existing=True,
        )

        self._scheduler.start()
        logger.info("Pipeline scheduler started")

    def stop(self) -> None:
        """Shut down the scheduler."""
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            logger.info("Pipeline scheduler stopped")

    # -- Jobs ------------------------------------------------------------------

    async def refresh_tle(self, triggered_by: str = "scheduler") -> PipelineRun:
        """Refresh TLE data from SpaceTrack + Celestrak."""
        run = PipelineRun(
            source="tle",
            status=PipelineStatus.RUNNING,
            triggered_by=triggered_by,
        )
        session = self._db_session_factory()
        try:
            session.add(run)
            await session.commit()

            total = 0

            # SpaceTrack
            try:
                async with SpaceTrackClient(cache=self._cache) as client:
                    objects = await client.fetch_all_objects()
                    total += len(objects)
            except Exception as exc:
                logger.warning("SpaceTrack refresh failed: %s", exc)

            # Celestrak
            try:
                satellites = await fetch_all_categories(self._cache)
                total += len(satellites)
            except Exception as exc:
                logger.warning("Celestrak refresh failed: %s", exc)

            run.status = PipelineStatus.SUCCESS
            run.records_fetched = total
            run.finished_at = datetime.now(UTC)
            await session.commit()
            logger.info("TLE refresh completed: %d records", total)
        except Exception as exc:
            run.status = PipelineStatus.FAILED
            run.error_message = str(exc)
            run.finished_at = datetime.now(UTC)
            await session.commit()
            logger.error("TLE refresh failed: %s", exc)
        finally:
            await session.close()

        return run

    async def refresh_vizier(self, triggered_by: str = "scheduler") -> PipelineRun:
        """Refresh VizieR popular catalog cache."""
        run = PipelineRun(
            source="vizier",
            status=PipelineStatus.RUNNING,
            triggered_by=triggered_by,
        )
        session = self._db_session_factory()
        try:
            session.add(run)
            await session.commit()

            total = 0
            source = VizierSource(cache=self._cache)
            for catalog_key in CATALOGS:
                try:
                    results = await source.query_catalog(
                        catalog_key, ra=0.0, dec=0.0, radius=0.01
                    )
                    total += len(results)
                except Exception as exc:
                    logger.warning("VizieR catalog %s refresh failed: %s", catalog_key, exc)

            run.status = PipelineStatus.SUCCESS
            run.records_fetched = total
            run.finished_at = datetime.now(UTC)
            await session.commit()
            logger.info("VizieR refresh completed: %d records", total)
        except Exception as exc:
            run.status = PipelineStatus.FAILED
            run.error_message = str(exc)
            run.finished_at = datetime.now(UTC)
            await session.commit()
            logger.error("VizieR refresh failed: %s", exc)
        finally:
            await session.close()

        return run

    # -- Manual trigger --------------------------------------------------------

    async def run_job_now(self, job_id: str, triggered_by: str) -> PipelineRun:
        """Trigger a job manually by ID.

        Raises ``ValueError`` if the job_id is unknown.
        """
        if job_id not in VALID_JOBS:
            msg = f"Unknown job: {job_id!r}. Valid: {sorted(VALID_JOBS)}"
            raise ValueError(msg)

        if job_id == JOB_REFRESH_TLE:
            return await self.refresh_tle(triggered_by=triggered_by)
        return await self.refresh_vizier(triggered_by=triggered_by)

    # -- Introspection ---------------------------------------------------------

    def get_jobs_info(self) -> list[dict]:
        """Return metadata for all scheduled jobs."""
        if self._scheduler is None:
            return []
        result = []
        for job in self._scheduler.get_jobs():
            result.append(
                {
                    "job_id": job.id,
                    "name": job.name,
                    "next_run_time": (
                        job.next_run_time.isoformat() if job.next_run_time else None
                    ),
                }
            )
        return result

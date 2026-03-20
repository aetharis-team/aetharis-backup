"""Pipeline scheduler -- periodic TLE and catalog refreshes via APScheduler 3.x."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from backend.core.pipeline_models import PipelineRun, PipelineStatus
from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES
from backend.shared.data_sources.satellite_fetcher import fetch_satellites
from backend.shared.data_sources.spacetrack import SpaceTrackClient

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.config import Settings
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

JOB_REFRESH_SATELLITES = "refresh_satellites"
JOB_REFRESH_VIZIER = "refresh_vizier"
JOB_PURGE_DELETED_USERS = "purge_deleted_users"

VALID_JOBS = {JOB_REFRESH_SATELLITES, JOB_REFRESH_VIZIER, JOB_PURGE_DELETED_USERS}


PURGE_GRACE_HOURS = 48


async def purge_deleted_users(db: AsyncSession, redis: RedisCache | None = None) -> int:
    """Hard-delete users whose deletion_requested_at is older than PURGE_GRACE_HOURS.

    Returns the number of users purged.
    """
    from backend.core.gdpr_service import GDPRService
    from backend.core.models import User

    cutoff = datetime.now(UTC) - timedelta(hours=PURGE_GRACE_HOURS)
    result = await db.execute(
        select(User).where(
            User.deletion_requested_at.isnot(None),
            User.deletion_requested_at < cutoff,
        )
    )
    users = result.scalars().all()
    gdpr = GDPRService()
    redis_conn = redis._redis if redis else None
    count = 0
    for user in users:
        try:
            await gdpr.purge_user(user.id, db, redis=redis_conn)
            count += 1
        except Exception:
            logger.exception("Failed to purge user %s", user.id)
    if count:
        logger.info("Purged %d expired users", count)
    return count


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
            self.refresh_satellites,
            "interval",
            hours=self._settings.satellite_refresh_interval_hours,
            id=JOB_REFRESH_SATELLITES,
            name="Refresh satellite data (SpaceTrack + Celestrak)",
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
        self._scheduler.add_job(
            self._purge_deleted_users,
            "interval",
            hours=24,
            id=JOB_PURGE_DELETED_USERS,
            name="Purge expired deleted user accounts (GDPR)",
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

    async def refresh_satellites(self, triggered_by: str = "scheduler") -> PipelineRun:
        """Refresh satellite data from SpaceTrack + Celestrak."""
        run = PipelineRun(
            source="satellites",
            status=PipelineStatus.RUNNING,
            triggered_by=triggered_by,
        )
        async with self._db_session_factory() as session:
            try:
                session.add(run)
                await session.commit()

                total = 0

                # SpaceTrack (with Redis-cached comprehensive catalog)
                try:
                    async with SpaceTrackClient(cache=self._cache) as client:
                        objects = await client.fetch_comprehensive_catalog(force_refresh=True)
                        total += len(objects)
                except Exception as exc:
                    logger.warning("SpaceTrack refresh failed: %s", exc)

                # Celestrak (with Space-Track fallback per category)
                for cat in SATELLITE_CATEGORIES:
                    try:
                        satellites = await fetch_satellites(
                            self._cache, cat, limit=200, force_refresh=True
                        )
                        total += len(satellites)
                    except Exception as exc:
                        logger.warning("Satellite refresh failed for '%s': %s", cat, exc)

                run.records_fetched = total
                if total > 0:
                    run.status = PipelineStatus.SUCCESS
                    logger.info("Satellite refresh completed: %d records", total)
                else:
                    run.status = PipelineStatus.FAILED
                    run.error_message = "All sources failed: 0 records fetched"
                    logger.error("Satellite refresh: all sources failed, 0 records")
                run.finished_at = datetime.now(UTC)
                await session.commit()
            except Exception as exc:
                logger.error("Satellite refresh failed: %s", exc)
                run.status = PipelineStatus.FAILED
                run.error_message = str(exc)
                run.finished_at = datetime.now(UTC)
                try:
                    await session.commit()
                except Exception:
                    logger.warning("Failed to record satellite refresh error in DB")

        return run

    async def refresh_vizier(self, triggered_by: str = "scheduler") -> PipelineRun:
        """Refresh VizieR popular catalog cache."""
        run = PipelineRun(
            source="vizier",
            status=PipelineStatus.RUNNING,
            triggered_by=triggered_by,
        )
        async with self._db_session_factory() as session:
            try:
                session.add(run)
                await session.commit()

                # F-362: VizieR cache warming removed -- querying a fixed
                # ra=0.0 dec=0.0 point cached data no user would ever request.
                # Meaningful warming requires per-user POI coordinates.
                logger.info("VizieR refresh: skipped (per-user cache warming not implemented)")

                run.status = PipelineStatus.SUCCESS
                run.records_fetched = 0
                run.finished_at = datetime.now(UTC)
                await session.commit()
                logger.info("VizieR refresh completed (no-op)")
            except Exception as exc:
                logger.error("VizieR refresh failed: %s", exc)
                run.status = PipelineStatus.FAILED
                run.error_message = str(exc)
                run.finished_at = datetime.now(UTC)
                try:
                    await session.commit()
                except Exception:
                    logger.warning("Failed to record VizieR error status in DB")

        return run

    async def _purge_deleted_users(self) -> None:
        """Scheduled job: purge expired deleted user accounts."""
        async with self._db_session_factory() as session:
            try:
                count = await purge_deleted_users(session, redis=self._cache)
                logger.info("Purge job completed: %d users removed", count)
            except Exception:
                logger.exception("Purge deleted users job failed")

    # -- Manual trigger --------------------------------------------------------

    async def run_job_now(self, job_id: str, triggered_by: str) -> PipelineRun:
        """Trigger a job manually by ID.

        Raises ``ValueError`` if the job_id is unknown.
        """
        if job_id not in VALID_JOBS:
            msg = f"Unknown job: {job_id!r}. Valid: {sorted(VALID_JOBS)}"
            raise ValueError(msg)

        if job_id == JOB_REFRESH_SATELLITES:
            return await self.refresh_satellites(triggered_by=triggered_by)
        if job_id == JOB_REFRESH_VIZIER:
            return await self.refresh_vizier(triggered_by=triggered_by)
        # purge_deleted_users doesn't return a PipelineRun
        await self._purge_deleted_users()
        return PipelineRun(
            source="gdpr_purge",
            status=PipelineStatus.SUCCESS,
            triggered_by=triggered_by,
            finished_at=datetime.now(UTC),
        )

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
                    "next_run_time": (job.next_run_time.isoformat() if job.next_run_time else None),
                }
            )
        return result

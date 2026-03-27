"""Pipeline scheduler -- periodic TLE and catalog refreshes via APScheduler 3.x."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select

from backend.core.pipeline_models import PipelineRun, PipelineStatus
from backend.shared.data_sources.sync_service import SatelliteSyncService
from backend.shared.orbital.czml_precomputer import CZMLPrecomputer

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.config import Settings
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

# Backoff multipliers indexed by consecutive failure count (1-based).
# With base_interval=2h: 1st fail -> 4h, 2nd -> 8h, 3rd+ -> 24h
BACKOFF_MULTIPLIERS = [2, 4, 12]
REDIS_KEY_SATELLITE_FAILURES = "scheduler:satellites:failures"

JOB_REFRESH_SATELLITES = "refresh_satellites"
JOB_PURGE_DELETED_USERS = "purge_deleted_users"

VALID_JOBS = {JOB_REFRESH_SATELLITES, JOB_PURGE_DELETED_USERS}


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
            hours=self._settings.satellite_sync_interval_hours,
            id=JOB_REFRESH_SATELLITES,
            name="Sync satellite data (SpaceTrack + Celestrak -> DB)",
            replace_existing=True,
            misfire_grace_time=600,
            coalesce=True,
            max_instances=1,
        )
        self._scheduler.add_job(
            self._purge_deleted_users,
            "interval",
            hours=24,
            id=JOB_PURGE_DELETED_USERS,
            name="Purge expired deleted user accounts (GDPR)",
            replace_existing=True,
            misfire_grace_time=3600,
            coalesce=True,
            max_instances=1,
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
        """Sync satellite data from SpaceTrack + Celestrak into PostgreSQL."""
        run = PipelineRun(
            source="satellites",
            status=PipelineStatus.RUNNING,
            triggered_by=triggered_by,
        )
        async with self._db_session_factory() as session:
            try:
                session.add(run)
                await session.commit()

                precomputer = CZMLPrecomputer(
                    db=session,
                    cache=self._cache,
                    categories=self._settings.czml_precompute_categories,
                    propagation_minutes=self._settings.czml_precompute_propagation_minutes,
                )
                sync_service = SatelliteSyncService(session, self._cache, precomputer=precomputer)
                total, errors = await sync_service.sync_all()

                run.records_fetched = total
                if total > 0 and errors:
                    run.status = PipelineStatus.PARTIAL
                    run.error_message = "; ".join(errors)
                    logger.warning(
                        "Satellite sync partial: %d records, errors: %s",
                        total,
                        "; ".join(errors),
                    )
                elif total > 0:
                    run.status = PipelineStatus.SUCCESS
                    logger.info("Satellite sync completed: %d records", total)
                else:
                    run.status = PipelineStatus.FAILED
                    run.error_message = "; ".join(errors) if errors else "0 records synced"
                    logger.error("Satellite sync: all sources failed, 0 records")
                run.finished_at = datetime.now(UTC)
                await session.commit()
            except Exception as exc:
                logger.error("Satellite sync failed: %s", exc)
                run.status = PipelineStatus.FAILED
                run.error_message = str(exc)
                run.finished_at = datetime.now(UTC)
                try:
                    await session.commit()
                except Exception:
                    logger.warning("Failed to record satellite sync error in DB")

        # Backoff logic: adjust schedule based on outcome
        await self._update_backoff(run.status)

        return run

    async def _update_backoff(self, status: PipelineStatus) -> None:
        """Adjust the satellite refresh interval based on consecutive failures.

        On FAILED: increment Redis counter, reschedule with backoff.
        On SUCCESS/PARTIAL: reset counter, restore base interval if modified.
        """
        redis = self._cache._redis
        base_hours = self._settings.satellite_sync_interval_hours

        try:
            if status == PipelineStatus.FAILED:
                failures = await redis.incr(REDIS_KEY_SATELLITE_FAILURES)
                multiplier_idx = min(failures, len(BACKOFF_MULTIPLIERS)) - 1
                multiplier = BACKOFF_MULTIPLIERS[multiplier_idx]
                new_hours = base_hours * multiplier
                self._reschedule_satellite_job(new_hours)
                logger.warning(
                    "Satellite sync FAILED (%d consecutive). Next interval: %dh",
                    failures,
                    new_hours,
                )
            elif status in (PipelineStatus.SUCCESS, PipelineStatus.PARTIAL):
                prev_failures = await redis.get(REDIS_KEY_SATELLITE_FAILURES)
                await redis.set(REDIS_KEY_SATELLITE_FAILURES, 0)
                if prev_failures is not None and int(prev_failures) > 0:
                    self._reschedule_satellite_job(base_hours)
                    logger.info("Satellite sync recovered. Interval restored to %dh", base_hours)
        except Exception:
            logger.warning("Failed to update backoff state in Redis", exc_info=True)

    def _reschedule_satellite_job(self, hours: int) -> None:
        """Reschedule the satellite refresh job with a new interval."""
        if self._scheduler is None:
            return
        try:
            self._scheduler.reschedule_job(
                JOB_REFRESH_SATELLITES,
                trigger=IntervalTrigger(hours=hours),
            )
        except Exception:
            logger.warning("Failed to reschedule satellite job", exc_info=True)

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

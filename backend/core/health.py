"""Health check service for liveness and readiness probes."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import redis.asyncio as aioredis
from sqlalchemy import text

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class HealthService:
    """Check connectivity to dependent services (DB, Redis)."""

    @staticmethod
    async def check_db(db: AsyncSession) -> bool:
        """SELECT 1 to verify DB connectivity."""
        try:
            await db.execute(text("SELECT 1"))
            return True
        except Exception:
            logger.warning("Health check: database unreachable")
            return False

    @staticmethod
    async def check_redis(redis_url: str) -> bool:
        """PING Redis to verify connectivity."""
        try:
            r = aioredis.from_url(redis_url)
            await r.ping()
            await r.aclose()
            return True
        except Exception:
            logger.warning("Health check: Redis unreachable")
            return False

    @staticmethod
    async def readiness(db: AsyncSession, redis_url: str) -> dict[str, Any]:
        """Return status + details for DB and Redis."""
        db_ok = await HealthService.check_db(db)
        redis_ok = await HealthService.check_redis(redis_url)
        status = "ok" if (db_ok and redis_ok) else "degraded"
        return {"status": status, "db": db_ok, "redis": redis_ok}

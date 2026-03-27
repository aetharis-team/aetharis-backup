"""Bandwidth tracking for CelesTrak HTTP responses.

Accumulates daily byte counts in Redis (atomic INCRBY) with 48h TTL
and emits threshold warnings/errors when approaching the daily limit.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = logging.getLogger(__name__)

_KEY_PREFIX = "aetharis:bandwidth:celestrak"
_TTL_SECONDS = 172800  # 48h


class BandwidthTracker:
    """Track daily CelesTrak HTTP bandwidth via Redis counters."""

    def __init__(
        self,
        redis: Redis,  # type: ignore[type-arg]
        warn_mb: int = 80,
        error_mb: int = 95,
    ) -> None:
        self._redis = redis
        self._warn_mb = warn_mb
        self._error_mb = error_mb

    def _today_key(self) -> str:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        return f"{_KEY_PREFIX}:{today}"

    async def record_bytes(self, n: int) -> None:
        """Atomically increment today's byte counter by *n* and set TTL.

        Uses a Redis pipeline (INCRBY + EXPIRE) for atomicity.
        """
        if n <= 0:
            return
        key = self._today_key()
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.incrby(key, n)
                pipe.expire(key, _TTL_SECONDS)
                await pipe.execute()
        except Exception:
            logger.warning("Failed to record bandwidth: %s bytes", n, exc_info=True)

    async def get_today_mb(self) -> float:
        """Return today's accumulated bandwidth in megabytes."""
        key = self._today_key()
        try:
            raw = await self._redis.get(key)
        except Exception:
            logger.warning("Failed to read bandwidth counter", exc_info=True)
            return 0.0
        if raw is None:
            return 0.0
        return int(raw) / (1024 * 1024)

    async def check_thresholds(self) -> tuple[float, str]:
        """Return ``(today_mb, level)`` where level is ``"ok"``, ``"warning"``, or ``"error"``.

        Emits a log message when the threshold is exceeded.
        """
        mb = await self.get_today_mb()
        if mb >= self._error_mb:
            logger.error(
                "CelesTrak bandwidth ERROR: %.1f MB today (threshold %s MB)",
                mb,
                self._error_mb,
            )
            return mb, "error"
        if mb >= self._warn_mb:
            logger.warning(
                "CelesTrak bandwidth WARNING: %.1f MB today (threshold %s MB)",
                mb,
                self._warn_mb,
            )
            return mb, "warning"
        return mb, "ok"

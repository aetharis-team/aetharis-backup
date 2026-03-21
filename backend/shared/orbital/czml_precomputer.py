"""Pre-compute CZML per satellite category and store in Redis."""

from __future__ import annotations

import asyncio
import logging
import math
from typing import TYPE_CHECKING, Any

from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.orbital.czml import generate_czml
from backend.shared.orbital.propagator import BatchPropagationResult, propagate_batch

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.models import SatelliteCatalog

logger = logging.getLogger(__name__)

_CATEGORY_LIMIT = 10_000
_STEP_MINUTES = 1


class CZMLPrecomputer:
    """Pre-computes CZML data per satellite category and caches in Redis.

    Reads satellites from the local PostgreSQL catalog, runs batch SGP4
    propagation, generates CZML packets, and stores them in Redis for
    instant serving by Globe3DService.
    """

    CACHE_SOURCE = "czml_precomputed"

    def __init__(
        self,
        db: AsyncSession,
        cache: RedisCache,
        *,
        categories: set[str] | None = None,
        propagation_minutes: int = 120,
    ) -> None:
        self._db = db
        self._cache = cache
        self._repo = SatelliteRepository(db)
        self._categories = categories if categories is not None else set(SATELLITE_CATEGORIES)
        self._propagation_minutes = propagation_minutes

    async def precompute_all(self) -> list[str]:
        """Pre-compute CZML for all configured categories.

        Returns list of error messages (empty = full success).
        Category-level isolation: one failure does not abort others.
        """
        errors: list[str] = []
        for category in sorted(self._categories):
            try:
                count = await self.precompute_category(category)
                logger.info("CZML precomputed [%s]: %d objects", category, count)
            except Exception as exc:
                msg = f"CZML precompute [{category}] failed: {exc}"
                logger.warning(msg)
                errors.append(msg)
        return errors

    async def precompute_category(self, category: str) -> int:
        """Pre-compute CZML for a single category and store in Redis.

        Returns the number of satellites in the generated CZML.
        """
        satellites = await self._repo.get_by_category(category, limit=_CATEGORY_LIMIT)

        if not satellites:
            await self._store(
                category, [{"id": "document", "name": "Satellites", "version": "1.0"}], 0
            )
            return 0

        hours_ahead = math.ceil(self._propagation_minutes / 60) or 1
        omm_list = [sat.omm_fields for sat in satellites]

        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None, propagate_batch, omm_list, hours_ahead, _STEP_MINUTES
        )

        sat_dicts = self._build_sat_dicts(satellites, result, _STEP_MINUTES)

        czml_packets = await loop.run_in_executor(None, generate_czml, sat_dicts, hours_ahead)

        await self._store(category, czml_packets, len(sat_dicts))
        return len(sat_dicts)

    def _build_sat_dicts(
        self,
        satellites: list[SatelliteCatalog],
        result: BatchPropagationResult,
        step_minutes: int,
    ) -> list[dict[str, Any]]:
        """Bridge SatelliteCatalog + BatchPropagationResult -> generate_czml input."""
        n_steps = len(result.times_iso)
        time_offsets = [i * step_minutes * 60.0 for i in range(n_steps)]

        sat_dicts: list[dict[str, Any]] = []
        for sat_idx, sat in enumerate(satellites):
            if not result.valid_mask[sat_idx].any():
                logger.warning("CZML skip NORAD %d: all SGP4 steps failed", sat.norad_id)
                continue

            cartographic: list[float] = []
            for step_idx in range(n_steps):
                if result.valid_mask[sat_idx, step_idx]:
                    cartographic.extend(
                        [
                            time_offsets[step_idx],
                            float(result.lons[sat_idx, step_idx]),
                            float(result.lats[sat_idx, step_idx]),
                            float(result.alts_km[sat_idx, step_idx]) * 1000,
                        ]
                    )

            sat_dicts.append(
                {
                    "name": sat.object_name,
                    "norad_id": sat.norad_id,
                    "object_type": sat.object_type or "PAYLOAD",
                    "trajectory": cartographic,
                }
            )

        return sat_dicts

    async def _store(
        self,
        category: str,
        czml_packets: list[dict[str, Any]],
        object_count: int,
    ) -> None:
        """Store pre-computed CZML in Redis with TTL matching propagation window."""
        ttl = self._propagation_minutes * 60
        await self._cache.set(
            self.CACHE_SOURCE,
            category,
            {"czml": czml_packets, "object_count": object_count},
            ttl=ttl,
        )

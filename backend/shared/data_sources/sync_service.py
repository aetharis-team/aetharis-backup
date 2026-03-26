"""Background sync service: CelesTrak + SpaceTrack -> PostgreSQL."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from backend.shared.data_sources.celestrak import (
    SATELLITE_CATEGORIES,
    Satellite,
    fetch_celestrak,
)
from backend.shared.data_sources.models import SatelliteCatalog
from backend.shared.data_sources.satellite_fetcher import spaceobject_to_satellite
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.data_sources.spacetrack import SpaceTrackClient

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache
    from backend.shared.orbital.czml_precomputer import CZMLPrecomputer

logger = logging.getLogger(__name__)


@dataclass
class SyncResult:
    """Result of a sync operation."""

    source: str
    records_synced: int = 0
    errors: list[str] | None = None


class SatelliteSyncService:
    """Orchestrates satellite data sync from external sources to PostgreSQL.

    Fetches from CelesTrak and SpaceTrack, converts to SatelliteCatalog models,
    and upserts into the local catalog. Dedup is handled at DB level via
    ON CONFLICT with epoch comparison.
    """

    def __init__(
        self,
        db: AsyncSession,
        cache: RedisCache,
        precomputer: CZMLPrecomputer | None = None,
    ) -> None:
        self._db = db
        self._cache = cache
        self._repo = SatelliteRepository(db)
        self._precomputer = precomputer

    async def sync_all(self) -> tuple[int, list[str]]:
        """Run full sync: SpaceTrack then CelesTrak.

        Returns (total_records_synced, errors).
        """
        total = 0
        errors: list[str] = []

        # SpaceTrack first (comprehensive catalog)
        st_result = await self.sync_spacetrack()
        total += st_result.records_synced
        if st_result.errors:
            errors.extend(st_result.errors)

        # CelesTrak (10 categories)
        ct_result = await self.sync_celestrak()
        total += ct_result.records_synced
        if ct_result.errors:
            errors.extend(ct_result.errors)

        # Invalidate Redis satellite caches so endpoints serve fresh data
        await self._invalidate_caches()

        # Pre-compute CZML per category (#307)
        if self._precomputer is not None:
            precompute_errors = await self._precomputer.precompute_all()
            errors.extend(precompute_errors)

        return total, errors

    async def sync_spacetrack(self) -> SyncResult:
        """Fetch SpaceTrack comprehensive catalog and upsert to DB."""
        result = SyncResult(source="spacetrack")
        try:
            async with SpaceTrackClient(cache=self._cache) as client:
                objects = await client.fetch_comprehensive_catalog(force_refresh=True)

            if not objects:
                logger.warning("SpaceTrack sync: 0 objects returned")
                return result

            models = [
                SatelliteCatalog.from_satellite(
                    spaceobject_to_satellite(obj),
                    source="spacetrack",
                    categories=["spacetrack"],
                )
                for obj in objects
            ]

            result.records_synced = await self._repo.upsert_batch(models)
            await self._db.commit()
            logger.info("SpaceTrack sync: %d records upserted", result.records_synced)

        except Exception as exc:
            error_msg = f"SpaceTrack sync failed: {exc}"
            logger.warning(error_msg)
            result.errors = [error_msg]

        return result

    async def sync_celestrak(self) -> SyncResult:
        """Fetch all CelesTrak categories and upsert to DB."""
        result = SyncResult(source="celestrak")
        errors: list[str] = []
        total = 0

        for category in SATELLITE_CATEGORIES:
            try:
                satellites: list[Satellite] = await fetch_celestrak(
                    self._cache, category, limit=10_000, force_refresh=True
                )

                if not satellites:
                    continue

                models = [
                    SatelliteCatalog.from_satellite(
                        sat,
                        source="celestrak",
                        categories=[category],
                    )
                    for sat in satellites
                ]

                count = await self._repo.upsert_batch(models)
                await self._db.commit()
                total += count
                logger.info("CelesTrak sync [%s]: %d records upserted", category, count)

            except Exception as exc:
                error_msg = f"CelesTrak sync [{category}] failed: {exc}"
                logger.warning(error_msg)
                errors.append(error_msg)

        result.records_synced = total
        if errors:
            result.errors = errors
        return result

    async def _invalidate_caches(self) -> None:
        """Invalidate Redis satellite caches after DB sync."""
        try:
            await self._cache.delete_pattern("celestrak", "*")
            await self._cache.delete_pattern("spacetrack", "*")
        except Exception as exc:
            logger.warning("Cache invalidation failed: %s", exc)

"""Background sync service: CelesTrak + SpaceTrack -> PostgreSQL."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from backend.shared.data_sources.celestrak import (
    SATELLITE_CATEGORIES,
    Satellite,
    fetch_celestrak,
)
from backend.shared.data_sources.health import HEALTH_CACHE_SOURCE
from backend.shared.data_sources.models import SatelliteCatalog
from backend.shared.data_sources.satellite_fetcher import spaceobject_to_satellite
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.data_sources.spacetrack import SpaceObject, SpaceTrackClient

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache
    from backend.shared.orbital.czml_precomputer import CZMLPrecomputer

logger = logging.getLogger(__name__)

SYNC_METADATA_SOURCE = "sync_metadata"
SYNC_METADATA_TTL = 86400  # 24h -- survive between scheduled syncs

_STATION_PATTERNS = ("ISS (", "ZARYA", "TIANGONG", "CSS (")


def _map_spacetrack_categories(obj: SpaceObject) -> list[str]:
    """Mappe un SpaceObject vers les catégories Celestrak équivalentes."""
    cats = ["spacetrack"]  # toujours garder la source
    obj_type = obj.object_type or ""
    obj_name = obj.name or ""

    # Stations spatiales (pattern sur nom)
    if any(p in obj_name for p in _STATION_PATTERNS):
        cats.append("stations")
    # Constellations (prefix sur nom)
    if obj_name.startswith("STARLINK"):
        cats.append("starlink")
    if obj_name.startswith("ONEWEB"):
        cats.append("oneweb")
    # Type d'objet SpaceTrack
    if obj_type == "DEBRIS":
        cats.append("debris")
    if obj_type == "PAYLOAD":
        cats.append("active")
    # ROCKET BODY et UNKNOWN -> pas de mapping additionnel
    return cats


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

    async def _is_circuit_breaker_open(self, source: str) -> bool:
        """Check if the circuit breaker for a data source is open (unhealthy)."""
        try:
            health_data = await self._cache.get(HEALTH_CACHE_SOURCE, source)
            if health_data is not None and health_data.get("healthy") is False:
                return True
        except Exception:
            logger.warning("Failed to check circuit breaker for %s", source, exc_info=True)
        return False

    async def sync_all(self) -> tuple[int, list[str]]:
        """Run full sync: SpaceTrack then CelesTrak.

        Skips sources whose circuit breaker is open.
        Returns (total_records_synced, errors).
        """
        total = 0
        errors: list[str] = []
        st_synced = 0
        ct_synced = 0

        # SpaceTrack first (comprehensive catalog)
        if await self._is_circuit_breaker_open("spacetrack"):
            msg = "SpaceTrack skipped: circuit breaker open"
            logger.warning(msg)
            errors.append(msg)
        else:
            st_result = await self.sync_spacetrack()
            st_synced = st_result.records_synced
            total += st_synced
            if st_result.errors:
                errors.extend(st_result.errors)

        # CelesTrak (10 categories)
        if await self._is_circuit_breaker_open("celestrak"):
            msg = "CelesTrak skipped: circuit breaker open"
            logger.warning(msg)
            errors.append(msg)
        else:
            ct_result = await self.sync_celestrak()
            ct_synced = ct_result.records_synced
            total += ct_synced
            if ct_result.errors:
                errors.extend(ct_result.errors)

        # Invalidate Redis satellite caches so endpoints serve fresh data
        await self._invalidate_caches()

        # Write sync metadata for provenance tracking (#534)
        await self._write_sync_metadata(st_records=st_synced, ct_records=ct_synced)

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
                    categories=_map_spacetrack_categories(obj),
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
        """Fetch all CelesTrak categories, upsert, then purge stale tags.

        Three-phase flow (Collect + Upsert + Purge):
        1. **Collect** -- fetch each category; accumulate per-satellite
           categories and keep the satellite with the most recent epoch.
        2. **Upsert** -- single ``upsert_batch`` with merged categories.
        3. **Purge** -- for every successfully fetched category, remove
           the tag from satellites that no longer belong to it.

        A single ``commit`` covers both upsert and all purges so the
        operation is atomic (full rollback on unexpected error).
        """
        result = SyncResult(source="celestrak")
        errors: list[str] = []

        # -- Phase 1: Collect ------------------------------------------------
        category_map: dict[int, set[str]] = {}  # norad_id -> {categories}
        satellite_map: dict[int, Satellite] = {}  # norad_id -> best Satellite
        fetched_categories: set[str] = set()

        for i, category in enumerate(SATELLITE_CATEGORIES):
            if i > 0:
                logger.debug("CelesTrak: politeness delay 2.0s before [%s]", category)
                await asyncio.sleep(2.0)
            try:
                satellites: list[Satellite] = await fetch_celestrak(
                    self._cache, category, limit=10_000, force_refresh=True
                )

                if not satellites:
                    fetched_categories.add(category)
                    continue

                for sat in satellites:
                    category_map.setdefault(sat.norad_id, set()).add(category)

                    existing = satellite_map.get(sat.norad_id)
                    if existing is None:
                        satellite_map[sat.norad_id] = sat
                    else:
                        # Keep satellite with most recent epoch (None < any datetime)
                        if existing.epoch is None or (
                            sat.epoch is not None and sat.epoch > existing.epoch
                        ):
                            satellite_map[sat.norad_id] = sat

                fetched_categories.add(category)

            except Exception as exc:
                error_msg = f"CelesTrak sync [{category}] failed: {exc}"
                logger.warning(error_msg)
                errors.append(error_msg)

        # -- Phase 2: Upsert -------------------------------------------------
        total = 0
        if satellite_map:
            models = [
                SatelliteCatalog.from_satellite(
                    sat,
                    source="celestrak",
                    categories=sorted(category_map[norad_id]),
                )
                for norad_id, sat in satellite_map.items()
            ]
            total = await self._repo.upsert_batch(models)
            logger.info("CelesTrak sync: %d records upserted", total)

        # -- Phase 3: Purge --------------------------------------------------
        for category in fetched_categories:
            active_ids = [nid for nid, cats in category_map.items() if category in cats]
            purged = await self._repo.purge_category(category, active_ids)
            if purged:
                logger.info(
                    "CelesTrak purge [%s]: %d stale tags removed",
                    category,
                    purged,
                )

        # -- Single commit for upsert + purges --------------------------------
        await self._db.commit()

        result.records_synced = total
        if errors:
            result.errors = errors
        return result

    async def _write_sync_metadata(self, *, st_records: int, ct_records: int) -> None:
        """Write last-sync timestamps to Redis for provenance tracking (#534).

        Only writes metadata for sources that actually synced (record_count > 0).
        """
        now_iso = datetime.now(UTC).isoformat()
        try:
            if ct_records > 0:
                await self._cache.set(
                    SYNC_METADATA_SOURCE,
                    "last_sync:celestrak",
                    {
                        "timestamp": now_iso,
                        "source": "celestrak",
                        "record_count": ct_records,
                    },
                    ttl=SYNC_METADATA_TTL,
                )
            if st_records > 0:
                await self._cache.set(
                    SYNC_METADATA_SOURCE,
                    "last_sync:spacetrack",
                    {
                        "timestamp": now_iso,
                        "source": "spacetrack",
                        "record_count": st_records,
                    },
                    ttl=SYNC_METADATA_TTL,
                )
        except Exception:
            logger.warning("Failed to write sync metadata", exc_info=True)

    async def _invalidate_caches(self) -> None:
        """Invalidate Redis satellite caches after DB sync."""
        try:
            await self._cache.delete_pattern("celestrak", "*")
            await self._cache.delete_pattern("spacetrack", "*")
            await self._cache.delete_pattern("czml_precomputed", "*")
        except Exception as exc:
            logger.warning("Cache invalidation failed: %s", exc)

"""Satellite fetcher with Celestrak -> Space-Track fallback.

Provides a unified ``fetch_satellites()`` entry point that tries Celestrak first
(no auth, fast) and falls back to Space-Track (credentials required) when
Celestrak returns empty or errors out.

Post-#308: ``fetch_satellites()`` is deprecated for request-path use.
Services should read from ``SatelliteRepository`` (PostgreSQL) instead.
Use ``ensure_catalog_populated()`` for first-boot bootstrap only.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Literal

from sqlalchemy import text

from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES, Satellite, fetch_celestrak
from backend.shared.data_sources.spacetrack import SpaceObject, SpaceTrackClient

# Categories that MUST be present for the catalog to be considered populated.
# If any of these has 0 entries, bootstrap will fetch the missing ones.
ESSENTIAL_CATEGORIES: tuple[str, ...] = ("active", "stations")

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.satellite_repository import SatelliteRepository

logger = logging.getLogger(__name__)

# Prevents concurrent bootstrap when multiple requests arrive on a cold DB.
_bootstrap_lock = asyncio.Lock()

# Mapping: Celestrak GROUP -> Space-Track query strategy.
# None = no fallback available for this category.
_SPACETRACK_FALLBACK: dict[str, dict[str, str] | None] = {
    "stations": {"method": "norad_ids", "ids": "25544,48274"},
    "active": {"method": "type", "object_type": "PAYLOAD"},
    "starlink": {"method": "name", "pattern": "STARLINK~~"},
    "oneweb": {"method": "name", "pattern": "ONEWEB~~"},
    "visual": None,
    "weather": None,
    "noaa": None,
    "gps-ops": {"method": "name", "pattern": "GPS~~,NAVSTAR~~"},
    "galileo": {"method": "name", "pattern": "GSAT~~"},
    "debris": {"method": "type", "object_type": "DEBRIS"},
    "iridium-33-debris": {"method": "type", "object_type": "DEBRIS"},
    "fengyun-1c-debris": {"method": "type", "object_type": "DEBRIS"},
    "cosmos-1408-debris": {"method": "type", "object_type": "DEBRIS"},
}


def spaceobject_to_satellite(obj: SpaceObject) -> Satellite:
    """Convert a SpaceObject (Space-Track) to a Satellite (Celestrak)."""
    return Satellite(
        name=obj.name,
        norad_id=obj.norad_id,
        intl_designator=obj.intl_designator,
        omm=obj.omm,
        epoch=obj.epoch,
    )


async def _fetch_from_spacetrack(
    cache: RedisCache,
    category: str,
    limit: int,
) -> list[Satellite]:
    """Attempt to fetch satellites from Space-Track for the given category."""
    fallback_config = _SPACETRACK_FALLBACK.get(category)
    if fallback_config is None:
        logger.warning("No Space-Track fallback mapping for category '%s' -- skipping", category)
        return []

    async with SpaceTrackClient(cache=cache) as client:
        if not client.is_configured():
            logger.warning("Space-Track credentials not configured, cannot fallback")
            return []

        method = fallback_config["method"]
        objects: list[SpaceObject] = []

        if method == "type":
            objects = await client.fetch_tle_by_type(fallback_config["object_type"], limit=limit)
        elif method == "name":
            patterns = fallback_config["pattern"].split(",")
            for pattern in patterns:
                objects.extend(await client.fetch_by_name_pattern(pattern.strip(), limit=limit))
        elif method == "norad_ids":
            norad_ids = [int(x) for x in fallback_config["ids"].split(",")]
            objects = await client.fetch_by_norad_ids(norad_ids)

    return [spaceobject_to_satellite(o) for o in objects][:limit]


async def _fetch_from_spacetrack_catalog(
    cache: RedisCache,
    limit: int,
) -> list[Satellite]:
    """Fetch satellites from SpaceTrack comprehensive catalog (cached)."""
    async with SpaceTrackClient(cache=cache) as client:
        if not client.is_configured():
            logger.warning("SpaceTrack credentials not configured")
            return []
        objects = await client.fetch_comprehensive_catalog()
        return [spaceobject_to_satellite(o) for o in objects][:limit]


def _dedup_by_norad_id(satellites: list[Satellite]) -> list[Satellite]:
    """Deduplicate satellites by NORAD ID, keeping the first occurrence."""
    seen: set[int] = set()
    result: list[Satellite] = []
    for sat in satellites:
        if sat.norad_id not in seen:
            seen.add(sat.norad_id)
            result.append(sat)
    return result


async def fetch_satellites(
    cache: RedisCache,
    category: str,
    limit: int = 100,
    force_refresh: bool = False,
    source: Literal["celestrak", "spacetrack", "combined"] = "celestrak",
) -> list[Satellite]:
    """Fetch satellites from the specified source.

    Args:
        source: Data source to use. One of:
            - ``"celestrak"`` (default): Celestrak first, SpaceTrack fallback.
            - ``"spacetrack"``: SpaceTrack comprehensive catalog only.
            - ``"combined"``: Both sources merged, deduplicated by NORAD ID.

    Returns list[Satellite] (or [] if all sources fail).
    """
    if source == "spacetrack":
        try:
            return await _fetch_from_spacetrack_catalog(cache, limit)
        except Exception as exc:
            logger.warning("SpaceTrack fetch failed: %s", exc)
            return []

    if source == "combined":
        celestrak_sats: list[Satellite] = []
        spacetrack_sats: list[Satellite] = []

        # Fetch from Celestrak
        try:
            celestrak_sats = await fetch_celestrak(
                cache, category, limit=limit, force_refresh=force_refresh
            )
        except Exception as exc:
            logger.warning("Celestrak fetch failed for combined mode: %s", exc)

        # Fetch from SpaceTrack (graceful degradation)
        try:
            spacetrack_sats = await _fetch_from_spacetrack_catalog(cache, limit)
        except Exception as exc:
            logger.warning("SpaceTrack fetch failed for combined mode: %s", exc)

        if not celestrak_sats and not spacetrack_sats:
            return []

        # Merge: Celestrak first (priority), then SpaceTrack additions
        merged = _dedup_by_norad_id(celestrak_sats + spacetrack_sats)
        return merged[:limit]

    # Default: source == "celestrak" -- original behavior
    # Try Celestrak first
    try:
        satellites = await fetch_celestrak(
            cache, category, limit=limit, force_refresh=force_refresh
        )
        if satellites:
            return satellites
        logger.warning(
            "Celestrak returned 0 satellites for '%s', trying Space-Track fallback", category
        )
    except Exception as exc:
        logger.warning(
            "Celestrak fetch failed for '%s': %s, trying Space-Track fallback", category, exc
        )

    # Fallback to Space-Track
    try:
        satellites = await _fetch_from_spacetrack(cache, category, limit)
        if satellites:
            logger.info(
                "Space-Track fallback returned %d satellites for '%s'",
                len(satellites),
                category,
            )
            return satellites
    except Exception as exc:
        logger.error("Space-Track fallback also failed for '%s': %s", category, exc)

    return []


# SQL statement that recategorizes SpaceTrack entries based on object_name
# and object_type, mirroring the logic in sync_service._map_spacetrack_categories.
# Uses array_cat + ARRAY[...] and then deduplicates via DISTINCT unnest.
_RECATEGORIZE_SQL = text("""
    UPDATE shared_satellite_catalog
    SET categories = (
        SELECT ARRAY(SELECT DISTINCT unnest(
            ARRAY['spacetrack']
            || CASE WHEN object_name LIKE 'ISS (%' OR object_name LIKE 'ZARYA%'
                         OR object_name LIKE 'TIANGONG%' OR object_name LIKE 'CSS (%'
                    THEN ARRAY['stations'] ELSE ARRAY[]::text[] END
            || CASE WHEN object_name LIKE 'STARLINK%'
                    THEN ARRAY['starlink'] ELSE ARRAY[]::text[] END
            || CASE WHEN object_name LIKE 'ONEWEB%'
                    THEN ARRAY['oneweb'] ELSE ARRAY[]::text[] END
            || CASE WHEN object_type = 'DEBRIS'
                    THEN ARRAY['debris'] ELSE ARRAY[]::text[] END
            || CASE WHEN object_type = 'PAYLOAD'
                    THEN ARRAY['active'] ELSE ARRAY[]::text[] END
        ))
    ),
    updated_at = now()
    WHERE 'spacetrack' = ANY(categories) OR categories = '{}'
""")


async def recategorize_spacetrack_entries(db: AsyncSession) -> int:
    """Re-categorize existing SpaceTrack entries using name/type-based mapping.

    Applies category mapping (stations, starlink, oneweb, debris, active) to all
    rows tagged 'spacetrack', based on object_name patterns and object_type.
    This mirrors the logic of sync_service._map_spacetrack_categories but operates
    directly in SQL for efficiency on large catalogs.

    Returns the number of rows updated.
    """
    result = await db.execute(_RECATEGORIZE_SQL)
    count = result.rowcount  # type: ignore[union-attr]
    logger.info("Recategorized %d SpaceTrack entries", count)
    return count


async def _needs_recategorization(db: AsyncSession) -> bool:
    """Check if SpaceTrack entries exist without Celestrak category mappings.

    Returns True if there are rows tagged 'spacetrack' but missing expected
    categories like 'active', 'stations', etc. -- indicating they were imported
    before the category mapping was applied.
    """
    result = await db.execute(
        text(
            "SELECT EXISTS("
            "  SELECT 1 FROM shared_satellite_catalog"
            "  WHERE ('spacetrack' = ANY(categories) OR categories = '{}')"
            "  AND (categories = ARRAY['spacetrack'] OR categories = '{}')"
            "  AND object_type IN ('PAYLOAD', 'DEBRIS', 'ROCKET BODY')"
            "  LIMIT 1"
            ")"
        )
    )
    return bool(result.scalar())


async def _find_missing_essential_categories(
    repo: SatelliteRepository,
) -> list[str]:
    """Return essential categories that have 0 entries in the catalog."""
    missing: list[str] = []
    for category in ESSENTIAL_CATEGORIES:
        if await repo.count_by_category(category) == 0:
            missing.append(category)
    return missing


async def ensure_catalog_populated(db: AsyncSession, cache: RedisCache) -> None:
    """Bootstrap: populate missing essential categories from external APIs.

    Checks that each essential category (active, stations, ...) has at least
    one entry.  If any are missing, fetches them from CelesTrak and upserts
    into PostgreSQL.  When the catalog is completely empty, fetches *all*
    known categories (full bootstrap).

    Also re-categorizes existing SpaceTrack entries that are missing Celestrak
    category mappings (GH-528).

    Uses ``_bootstrap_lock`` to prevent concurrent bootstrap from multiple callers
    (lifespan + first requests). Double-checked: re-verifies after acquiring
    the lock in case another coroutine completed the bootstrap while waiting.
    """
    from backend.shared.data_sources.models import SatelliteCatalog
    from backend.shared.data_sources.satellite_repository import SatelliteRepository
    from backend.shared.orbital.czml_precomputer import CZMLPrecomputer

    repo = SatelliteRepository(db)
    count = await repo.count()

    # GH-528: even if catalog is populated, fix SpaceTrack entries missing categories
    if count > 0 and await _needs_recategorization(db):
        logger.info("GH-528: recategorizing SpaceTrack entries missing Celestrak categories")
        updated = await recategorize_spacetrack_entries(db)
        if updated > 0:
            await db.commit()
            logger.info("GH-528: recategorized %d entries", updated)

    # GH-529: check essential categories instead of just count > 0
    missing = await _find_missing_essential_categories(repo)
    if count > 0 and not missing:
        return

    # Determine which categories to bootstrap
    if count == 0:
        categories_to_fetch = list(SATELLITE_CATEGORIES)
        logger.info("Local catalog empty -- bootstrapping all categories from external APIs")
    else:
        categories_to_fetch = missing
        logger.info(
            "GH-529: essential categories missing: %s -- bootstrapping them",
            ", ".join(missing),
        )

    async with _bootstrap_lock:
        # Re-check after acquiring lock (another coroutine may have finished bootstrap)
        count = await repo.count()
        missing = await _find_missing_essential_categories(repo)
        if count > 0 and not missing:
            return
        categories_to_fetch = list(SATELLITE_CATEGORIES) if count == 0 else missing

        total_upserted = 0
        for category in categories_to_fetch:
            try:
                satellites = await fetch_celestrak(cache, category, limit=10_000)
                if not satellites:
                    continue
                entries = [
                    SatelliteCatalog.from_satellite(sat, source="celestrak", categories=[category])
                    for sat in satellites
                ]
                upserted = await repo.upsert_batch(entries)
                total_upserted += upserted
                logger.info("Bootstrap [%s]: %d satellites upserted", category, upserted)
            except Exception as exc:
                logger.warning("Bootstrap [%s] failed: %s", category, exc)

        if total_upserted > 0:
            await db.commit()
            logger.info(
                "Bootstrap complete: %d total satellites. Starting CZML precompute.",
                total_upserted,
            )
            try:
                precomputer = CZMLPrecomputer(db, cache)
                errors = await precomputer.precompute_all()
                if errors:
                    logger.warning("CZML precompute had %d errors: %s", len(errors), errors)
            except Exception as exc:
                logger.warning("CZML precompute after bootstrap failed: %s", exc)
        else:
            logger.warning("Bootstrap produced 0 satellites -- all API fetches failed")

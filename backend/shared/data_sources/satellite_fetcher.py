"""Satellite fetcher with Celestrak -> Space-Track fallback.

Provides a unified ``fetch_satellites()`` entry point that tries Celestrak first
(no auth, fast) and falls back to Space-Track (credentials required) when
Celestrak returns empty or errors out.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.shared.data_sources.celestrak import Satellite, fetch_tle
from backend.shared.data_sources.spacetrack import SpaceObject, SpaceTrackClient

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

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
}


def spaceobject_to_satellite(obj: SpaceObject) -> Satellite:
    """Convert a SpaceObject (Space-Track) to a Satellite (Celestrak)."""
    return Satellite(
        name=obj.name,
        norad_id=obj.norad_id,
        intl_designator=obj.intl_designator,
        tle_line1=obj.tle_line1,
        tle_line2=obj.tle_line2,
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


async def fetch_satellites(
    cache: RedisCache,
    category: str,
    limit: int = 100,
    force_refresh: bool = False,
) -> list[Satellite]:
    """Fetch satellites with automatic Celestrak -> Space-Track fallback.

    1. Try Celestrak via ``fetch_tle()``
    2. If result is empty or raises -> try Space-Track
    3. Return satellites (or [] if both fail)
    """
    # Try Celestrak first
    try:
        satellites = await fetch_tle(cache, category, limit=limit, force_refresh=force_refresh)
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

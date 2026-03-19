"""Celestrak TLE data source with async httpx and Redis caching.

Ported from App-RefactorV3/src/services/data_sources/celestrak.py.
Key changes: httpx async instead of sync, RedisCache instead of SQLite,
single-flight lock to prevent thundering herd.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx

from backend.shared.data_sources.spacetrack import validate_tle_line

if TYPE_CHECKING:
    import pandas as pd

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


class CelestrakFetchError(Exception):
    """Raised when Celestrak fetch fails and no stale cache is available."""


CELESTRAK_BASE_URL: str = (
    "https://celestrak.org/NORAD/elements/gp.php"  # fallback, overridden by Settings
)
CACHE_SOURCE = "celestrak"
DEFAULT_CACHE_TTL = 21600  # 6h in seconds

_RETRYABLE_STATUS = (502, 503, 504)
_MAX_RETRIES = 2
_RETRY_DELAY = 1.0

TLE_CATEGORIES: dict[str, str] = {
    "stations": "Stations spatiales (ISS, Tiangong)",
    "active": "Satellites actifs",
    "starlink": "Constellation Starlink",
    "oneweb": "Constellation OneWeb",
    "visual": "Satellites visibles a l'oeil nu",
    "weather": "Satellites meteorologiques",
    "noaa": "Satellites NOAA",
    "gps-ops": "Satellites GPS operationnels",
    "galileo": "Satellites Galileo",
    "debris": "Debris Cosmos-2251",
}

_CATEGORY_MAP: dict[str, str] = {
    "stations": "stations",
    "active": "active",
    "starlink": "starlink",
    "oneweb": "oneweb",
    "visual": "visual",
    "weather": "weather",
    "noaa": "noaa",
    "gps-ops": "gps-ops",
    "galileo": "galileo",
    "debris": "cosmos-2251-debris",
}

# Single-flight locks to prevent thundering herd (pre-populated to avoid race on first access)
_flight_locks: dict[str, asyncio.Lock] = {k: asyncio.Lock() for k in _CATEGORY_MAP}
_flight_lock = asyncio.Lock()


@dataclass
class Satellite:
    """A satellite with TLE orbital data from Celestrak."""

    name: str
    norad_id: int
    intl_designator: str
    tle_line1: str
    tle_line2: str
    epoch: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "norad_id": self.norad_id,
            "intl_designator": self.intl_designator,
            "tle_line1": self.tle_line1,
            "tle_line2": self.tle_line2,
            "epoch": self.epoch.isoformat() if self.epoch else None,
        }


def parse_tle_epoch(epoch_str: str) -> datetime | None:
    """Parse TLE epoch string (YYDDD.DDDDDDDD) to datetime."""
    try:
        year_2digit = int(epoch_str[:2])
        day_of_year = float(epoch_str[2:])
        year = 2000 + year_2digit if year_2digit < 57 else 1900 + year_2digit
        base = datetime(year, 1, 1, tzinfo=UTC)
        return base + timedelta(days=day_of_year - 1)
    except (ValueError, IndexError):
        return None


def parse_tle_text(tle_text: str) -> list[Satellite]:
    """Parse 3-line TLE text format into Satellite objects."""
    satellites: list[Satellite] = []
    lines = [line.strip() for line in tle_text.strip().split("\n") if line.strip()]

    i = 0
    while i < len(lines) - 2:
        name_line = lines[i]
        line1 = lines[i + 1]
        line2 = lines[i + 2]

        if not line1.startswith("1 ") or not line2.startswith("2 "):
            i += 1
            continue

        if not validate_tle_line(line1) or not validate_tle_line(line2):
            logger.warning(f"Invalid TLE checksum for '{name_line.strip()}', skipping")
            i += 3
            continue

        try:
            norad_id = int(line1[2:7].strip())
            intl_designator = line1[9:17].strip()
            epoch_str = line1[18:32].strip()
            epoch = parse_tle_epoch(epoch_str)

            satellites.append(
                Satellite(
                    name=name_line.strip(),
                    norad_id=norad_id,
                    intl_designator=intl_designator,
                    tle_line1=line1,
                    tle_line2=line2,
                    epoch=epoch,
                )
            )
        except (ValueError, IndexError) as e:
            logger.debug(f"Skipping malformed TLE entry '{name_line.strip()}': {e}")

        i += 3

    return satellites


async def _request_with_retry(
    client: httpx.AsyncClient, url: str, timeout: float = 30.0
) -> httpx.Response:
    """Async GET with retry on transient errors."""
    for attempt in range(_MAX_RETRIES + 1):
        try:
            resp = await client.get(url, timeout=timeout)
            if resp.status_code not in _RETRYABLE_STATUS or attempt == _MAX_RETRIES:
                resp.raise_for_status()
                return resp
            logger.warning(
                f"Celestrak returned {resp.status_code}, retrying ({attempt + 1}/{_MAX_RETRIES})"
            )
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            if attempt == _MAX_RETRIES:
                raise
            logger.warning(
                f"Celestrak request failed: {e}, retrying ({attempt + 1}/{_MAX_RETRIES})"
            )
        await asyncio.sleep(_RETRY_DELAY * (attempt + 1))

    raise RuntimeError(f"Celestrak request failed after {_MAX_RETRIES + 1} attempts")


def _parse_gp_json(data: list[dict[str, Any]]) -> list[Satellite]:
    """Parse Celestrak GP JSON response into Satellite objects.

    # TODO(OMM-migration): adapt to read OMM elements (MEAN_MOTION, ECCENTRICITY, etc.)
    # instead of TLE_LINE1/TLE_LINE2. See #232 for OMM migration (deadline: 2026-07-20).
    """
    satellites: list[Satellite] = []
    for entry in data:
        try:
            norad_id_raw = entry.get("NORAD_CAT_ID")
            if norad_id_raw is None or int(norad_id_raw) <= 0:
                continue

            tle1 = entry.get("TLE_LINE1", "")
            tle2 = entry.get("TLE_LINE2", "")
            if not tle1 or not tle2:
                continue

            if not validate_tle_line(tle1) or not validate_tle_line(tle2):
                logger.warning(f"Invalid TLE checksum for NORAD {norad_id_raw}, skipping")
                continue

            epoch_str = entry.get("EPOCH", "")
            epoch = datetime.fromisoformat(epoch_str.replace("Z", "+00:00")) if epoch_str else None

            satellites.append(
                Satellite(
                    name=entry.get("OBJECT_NAME", "Unknown"),
                    norad_id=int(norad_id_raw),
                    intl_designator=entry.get("OBJECT_ID", ""),
                    tle_line1=tle1,
                    tle_line2=tle2,
                    epoch=epoch,
                )
            )
        except (ValueError, KeyError, TypeError) as e:
            logger.debug(f"Skipping malformed GP entry: {e}")
            continue
    return satellites


def _reconstruct_satellites(data: list[dict[str, Any]] | None) -> list[Satellite]:
    """Reconstruct Satellite objects from cached dicts."""
    if not data:
        return []
    result: list[Satellite] = []
    for s in data:
        epoch = None
        if s.get("epoch"):
            with contextlib.suppress(ValueError, TypeError):
                epoch = datetime.fromisoformat(s["epoch"])
        result.append(
            Satellite(
                name=s["name"],
                norad_id=s["norad_id"],
                intl_designator=s["intl_designator"],
                tle_line1=s["tle_line1"],
                tle_line2=s["tle_line2"],
                epoch=epoch,
            )
        )
    return result


async def fetch_tle(
    cache: RedisCache,
    category: str = "stations",
    limit: int = 100,
    force_refresh: bool = False,
) -> list[Satellite]:
    """Fetch TLE data from Celestrak with Redis caching and single-flight lock.

    Args:
        cache: RedisCache instance
        category: TLE category to fetch
        limit: Maximum number of satellites to return
        force_refresh: Force refresh from API, bypassing cache
    """
    if not force_refresh:
        cached = await cache.get(CACHE_SOURCE, category)
        if cached is not None:
            return _reconstruct_satellites(cached)[:limit]

    # Single-flight: only one request per category at a time
    async with _flight_lock:
        if category not in _flight_locks:
            _flight_locks[category] = asyncio.Lock()
    flight = _flight_locks[category]

    async with flight:
        # Re-check cache after acquiring lock
        if not force_refresh:
            cached = await cache.get(CACHE_SOURCE, category)
            if cached is not None:
                return _reconstruct_satellites(cached)[:limit]

        group = _CATEGORY_MAP.get(category)
        if group is None:
            logger.warning(f"Unknown TLE category: {category!r}")
            return []

        from backend.core.config import get_settings

        base_url = get_settings().celestrak_base_url
        url = f"{base_url}?GROUP={group}&FORMAT=tle"

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await _request_with_retry(client, url)
            satellites = parse_tle_text(resp.text)

            await cache.set(
                CACHE_SOURCE,
                category,
                [sat.to_dict() for sat in satellites],
                ttl=DEFAULT_CACHE_TTL,
            )
            logger.info(f"Cached Celestrak {category}: {len(satellites)} satellites")
            return satellites[:limit]

        except (httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException) as e:
            logger.error(f"Celestrak fetch failed: {e}")
            stale = await cache.get(CACHE_SOURCE, category, allow_stale=True)
            if stale:
                return _reconstruct_satellites(stale)[:limit]
            raise CelestrakFetchError(
                f"Celestrak fetch failed for category '{category}' and no stale cache available"
            ) from e


async def fetch_iss(cache: RedisCache) -> Satellite | None:
    """Fetch ISS TLE from the stations category."""
    try:
        satellites = await fetch_tle(cache, "stations", limit=10)
    except CelestrakFetchError:
        logger.warning("Cannot fetch ISS: Celestrak unavailable and no stale cache")
        return None
    for sat in satellites:
        if "ISS" in sat.name.upper() or sat.norad_id == 25544:
            return sat
    return satellites[0] if satellites else None


async def fetch_all_categories(
    cache: RedisCache,
    categories: list[str] | None = None,
    limit_per_category: int = 200,
) -> list[Satellite]:
    """Fetch satellites from multiple categories with deduplication by NORAD ID."""
    if categories is None:
        categories = ["active", "stations", "starlink", "weather", "gps-ops", "galileo"]

    satellites_dict: dict[int, Satellite] = {}
    for cat in categories:
        try:
            sats = await fetch_tle(cache, cat, limit=limit_per_category)
            satellites_dict.update({sat.norad_id: sat for sat in sats})
        except Exception as e:
            logger.warning(f"Failed to fetch category '{cat}': {e}")
            continue

    return list(satellites_dict.values())


def get_tle_categories() -> dict[str, str]:
    """Return the available TLE categories."""
    return TLE_CATEGORIES


def get_satellite_by_norad(norad_id: int, satellites: list[Satellite]) -> Satellite | None:
    """Find a satellite by NORAD ID in a list."""
    for sat in satellites:
        if sat.norad_id == norad_id:
            return sat
    return None


def satellites_to_dataframe(satellites: list[Satellite]) -> pd.DataFrame:
    """Convert Satellite list to DataFrame."""
    import pandas as pd

    if not satellites:
        return pd.DataFrame()
    return pd.DataFrame([s.to_dict() for s in satellites])

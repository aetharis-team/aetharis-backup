"""Celestrak satellite data source with async httpx and Redis caching.

Fetches GP JSON (OMM format) from CelesTrak and converts to Satellite objects.
Ported from App-RefactorV3/src/services/data_sources/celestrak.py.
Key changes: httpx async instead of sync, RedisCache instead of SQLite,
single-flight lock to prevent thundering herd.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import httpx

from backend.shared.data_sources import HTTP_DEFAULT_HEADERS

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
DEFAULT_CACHE_TTL = 21600  # 6h in seconds -- fallback, prefer settings.celestrak_cache_ttl
COOLDOWN_PREFIX = "aetharis:celestrak:cooldown"

_RETRYABLE_STATUS = (502, 503, 504)
_MAX_RETRIES = 2
_RETRY_DELAY = 1.0

HEALTH_CACHE_SOURCE = "health"
HEALTH_CACHE_TTL = 300  # 5 minutes, aligned with health.py
HEALTH_CACHE_TTL_BANNED = 3600  # 1 hour: IP ban (403) needs longer cooldown

SATELLITE_CATEGORIES: dict[str, str] = {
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
    "iridium-33-debris": "Debris Iridium-33",
    "fengyun-1c-debris": "Debris Fengyun-1C",
    "cosmos-1408-debris": "Debris Cosmos-1408",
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
    "iridium-33-debris": "iridium-33-debris",
    "fengyun-1c-debris": "fengyun-1c-debris",
    "cosmos-1408-debris": "cosmos-1408-debris",
}

# Single-flight locks to prevent thundering herd (lazily created inside the event loop)
_flight_locks: dict[str, asyncio.Lock] = {}
_flight_lock: asyncio.Lock | None = None


@dataclass
class Satellite:
    """A satellite with OMM orbital data from Celestrak."""

    name: str
    norad_id: int
    intl_designator: str
    omm: dict[str, Any] = field(default_factory=dict)
    epoch: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "norad_id": self.norad_id,
            "intl_designator": self.intl_designator,
            "omm": self.omm,
            "epoch": self.epoch.isoformat() if self.epoch else None,
            "object_type": self.omm.get("OBJECT_TYPE"),
            "country": self.omm.get("COUNTRY_CODE"),
        }


_OMM_REQUIRED_FIELDS = frozenset(
    {
        "CLASSIFICATION_TYPE",
        "OBJECT_ID",
        "EPHEMERIS_TYPE",
        "ELEMENT_SET_NO",
        "REV_AT_EPOCH",
        "EPOCH",
        "ARG_OF_PERICENTER",
        "BSTAR",
        "ECCENTRICITY",
        "INCLINATION",
        "MEAN_ANOMALY",
        "MEAN_MOTION_DDOT",
        "MEAN_MOTION_DOT",
        "MEAN_MOTION",
        "RA_OF_ASC_NODE",
        "NORAD_CAT_ID",
    }
)


async def _request_with_retry(client: httpx.AsyncClient, url: str) -> httpx.Response:
    """Async GET with retry on transient errors and exponential backoff."""
    for attempt in range(_MAX_RETRIES + 1):
        try:
            resp = await client.get(url)
            if resp.status_code not in _RETRYABLE_STATUS or attempt == _MAX_RETRIES:
                resp.raise_for_status()
                return resp
            delay = _RETRY_DELAY * 2**attempt
            logger.warning(
                "Celestrak returned %s, retrying (%s/%s) in %ss",
                resp.status_code,
                attempt + 1,
                _MAX_RETRIES,
                delay,
            )
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            if attempt == _MAX_RETRIES:
                raise
            delay = _RETRY_DELAY * 2**attempt
            logger.warning(
                "Celestrak request failed: %s, retrying (%s/%s) in %ss",
                e,
                attempt + 1,
                _MAX_RETRIES,
                delay,
            )
        await asyncio.sleep(delay)

    raise RuntimeError(f"Celestrak request failed after {_MAX_RETRIES + 1} attempts")


def _parse_gp_json(data: list[dict[str, Any]]) -> list[Satellite]:
    """Parse Celestrak GP JSON response into Satellite objects with OMM data."""
    satellites: list[Satellite] = []
    for entry in data:
        try:
            norad_id_raw = entry.get("NORAD_CAT_ID")
            if norad_id_raw is None or int(norad_id_raw) <= 0:
                continue

            missing = _OMM_REQUIRED_FIELDS - entry.keys()
            if missing:
                logger.warning("GP entry NORAD %s missing OMM fields: %s", norad_id_raw, missing)
                continue

            epoch_str = entry.get("EPOCH", "")
            epoch = datetime.fromisoformat(epoch_str.replace("Z", "+00:00")) if epoch_str else None

            satellites.append(
                Satellite(
                    name=entry.get("OBJECT_NAME", "Unknown"),
                    norad_id=int(norad_id_raw),
                    intl_designator=entry.get("OBJECT_ID", ""),
                    omm=entry,
                    epoch=epoch,
                )
            )
        except (ValueError, KeyError, TypeError) as e:
            logger.warning("Skipping malformed GP entry: %s", e)
            continue
    return satellites


def _reconstruct_satellites(data: list[dict[str, Any]] | None) -> list[Satellite]:
    """Reconstruct Satellite objects from cached dicts."""
    if not data:
        return []
    result: list[Satellite] = []
    for s in data:
        if "omm" not in s:
            continue
        epoch = None
        if s.get("epoch"):
            with contextlib.suppress(ValueError, TypeError):
                epoch = datetime.fromisoformat(s["epoch"])
        result.append(
            Satellite(
                name=s["name"],
                norad_id=s["norad_id"],
                intl_designator=s["intl_designator"],
                omm=s["omm"],
                epoch=epoch,
            )
        )
    return result


async def _record_success(cache: RedisCache) -> None:
    """Reset circuit breaker on successful fetch: write healthy status to health cache.

    Mirrors SpaceTrackClient._record_success() to ensure the circuit breaker
    closes immediately after a successful request instead of waiting for TTL expiry.
    """
    await cache.set(
        HEALTH_CACHE_SOURCE,
        "celestrak",
        {
            "source": "celestrak",
            "healthy": True,
            "latency_ms": None,
            "last_checked": datetime.now(UTC).isoformat(),
            "error": None,
        },
        ttl=HEALTH_CACHE_TTL,
    )


async def fetch_celestrak(
    cache: RedisCache,
    category: str = "stations",
    limit: int = 100,
    force_refresh: bool = False,
) -> list[Satellite]:
    """Fetch satellite data from Celestrak (GP JSON) with Redis caching and single-flight lock.

    Args:
        cache: RedisCache instance
        category: Satellite category to fetch
        limit: Maximum number of satellites to return
        force_refresh: Force refresh from API, bypassing cache
    """
    if not force_refresh:
        cached = await cache.get(CACHE_SOURCE, category)
        if cached is not None:
            return _reconstruct_satellites(cached)[:limit]

    # Circuit breaker: skip HTTP if Celestrak is known-unhealthy
    health_data = await cache.get(HEALTH_CACHE_SOURCE, "celestrak")
    if health_data is not None and health_data.get("healthy") is False:
        logger.warning("Circuit breaker OPEN: Celestrak known-unhealthy, skipping HTTP request")
        stale = await cache.get(CACHE_SOURCE, category, allow_stale=True)
        if stale:
            return _reconstruct_satellites(stale)[:limit]
        raise CelestrakFetchError(
            f"Celestrak circuit breaker open for category '{category}' and no stale cache available"
        )

    from backend.core.config import get_settings

    settings = get_settings()

    # (A) Bandwidth hard-stop: block HTTP when approaching daily limit
    try:
        from backend.shared.data_sources.bandwidth import BandwidthTracker

        bw_tracker = BandwidthTracker(
            redis=cache._redis,
            warn_mb=settings.celestrak_bw_warn_mb,
            error_mb=settings.celestrak_bw_error_mb,
        )
        today_mb = await bw_tracker.get_today_mb()
        if today_mb >= settings.celestrak_bw_error_mb:
            logger.error(
                "Bandwidth hard-stop: %.1f MB today >= %s MB limit, blocking HTTP for %s",
                today_mb,
                settings.celestrak_bw_error_mb,
                category,
            )
            stale = await cache.get(CACHE_SOURCE, category, allow_stale=True)
            if stale:
                return _reconstruct_satellites(stale)[:limit]
            raise CelestrakFetchError(
                f"Bandwidth limit reached ({today_mb:.1f} MB) for '{category}' and no stale cache"
            )
    except CelestrakFetchError:
        raise
    except Exception:
        logger.warning("Bandwidth pre-check failed, proceeding with fetch")

    # (B) Request cooldown: max 1 HTTP request per category per cooldown period
    cooldown_key = f"{COOLDOWN_PREFIX}:{category}"
    try:
        cooldown_active = await cache._redis.get(cooldown_key)
        if cooldown_active is not None:
            stale = await cache.get(CACHE_SOURCE, category, allow_stale=True)
            if stale:
                logger.info(
                    "Cooldown active for %s (max 1 req/%ss), serving stale cache",
                    category,
                    settings.celestrak_cooldown_ttl,
                )
                return _reconstruct_satellites(stale)[:limit]
            logger.warning(
                "Cooldown active for %s but no stale cache, allowing fetch as safety valve",
                category,
            )
    except Exception:
        logger.warning("Cooldown check failed for %s, proceeding with fetch", category)

    # Single-flight: only one request per category at a time
    global _flight_lock
    if _flight_lock is None:
        _flight_lock = asyncio.Lock()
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
            logger.warning("Unknown satellite category: %r", category)
            return []

        base_url = settings.celestrak_base_url
        url = f"{base_url}?GROUP={group}&FORMAT=json"
        timeout = httpx.Timeout(float(settings.external_api_timeout), connect=5.0)
        cache_ttl = settings.celestrak_cache_ttl

        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                headers=HTTP_DEFAULT_HEADERS,
                proxy=settings.celestrak_proxy_url,
            ) as client:
                resp = await _request_with_retry(client, url)

            # Track bandwidth (best-effort, never blocks the fetch pipeline)
            resp_bytes = len(resp.content)
            logger.debug("CelesTrak %s response: %d bytes", category, resp_bytes)
            try:
                from backend.shared.data_sources.bandwidth import BandwidthTracker as BWT

                tracker = BWT(
                    redis=cache._redis,
                    warn_mb=settings.celestrak_bw_warn_mb,
                    error_mb=settings.celestrak_bw_error_mb,
                )
                await tracker.record_bytes(resp_bytes)
                await tracker.check_thresholds()
            except Exception:
                logger.warning("Bandwidth tracking failed for %s", category)

            satellites = _parse_gp_json(resp.json())

            await _record_success(cache)
            await cache.set(
                CACHE_SOURCE,
                category,
                [sat.to_dict() for sat in satellites],
                ttl=cache_ttl,
            )

            # (B) Set cooldown after successful fetch
            try:
                await cache._redis.setex(cooldown_key, settings.celestrak_cooldown_ttl, "1")
            except Exception:
                logger.warning("Failed to set cooldown for %s", category)

            logger.info("Cached Celestrak %s: %d satellites", category, len(satellites))
            return satellites[:limit]

        except httpx.HTTPStatusError as e:
            # (D) On HTTP 403, open circuit breaker immediately (Celestrak ban signal)
            if e.response.status_code == 403:
                logger.error(
                    "Celestrak returned 403 (likely IP ban) for %s, opening circuit breaker",
                    category,
                )
                await cache.set(
                    HEALTH_CACHE_SOURCE,
                    "celestrak",
                    {
                        "source": "celestrak",
                        "healthy": False,
                        "latency_ms": None,
                        "last_checked": datetime.now(UTC).isoformat(),
                        "error": "access_denied_403",
                    },
                    ttl=HEALTH_CACHE_TTL_BANNED,
                )
            else:
                logger.error("Celestrak fetch failed: %s", e)
            stale = await cache.get(CACHE_SOURCE, category, allow_stale=True)
            if stale:
                return _reconstruct_satellites(stale)[:limit]
            raise CelestrakFetchError(
                f"Celestrak fetch failed for category '{category}' and no stale cache available"
            ) from e
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            logger.error("Celestrak fetch failed: %s", e)
            stale = await cache.get(CACHE_SOURCE, category, allow_stale=True)
            if stale:
                return _reconstruct_satellites(stale)[:limit]
            raise CelestrakFetchError(
                f"Celestrak fetch failed for category '{category}' and no stale cache available"
            ) from e


async def fetch_iss(cache: RedisCache) -> Satellite | None:
    """Fetch ISS satellite data from the stations category."""
    try:
        satellites = await fetch_celestrak(cache, "stations", limit=10)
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
            sats = await fetch_celestrak(cache, cat, limit=limit_per_category)
            satellites_dict.update({sat.norad_id: sat for sat in sats})
        except Exception as e:
            logger.warning("Failed to fetch category '%s': %s", cat, e)
            continue

    return list(satellites_dict.values())


def get_satellite_categories() -> dict[str, str]:
    """Return the available satellite categories."""
    return SATELLITE_CATEGORIES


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

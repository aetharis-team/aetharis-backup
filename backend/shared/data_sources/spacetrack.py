"""Space-Track.org API client with async httpx and Redis caching.

Ported from App-RefactorV3/src/services/data_sources/spacetrack.py.
Key changes: httpx async instead of requests sync, RedisCache instead of JSON files.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx

from backend.core.config import get_settings
from backend.shared.data_sources import HTTP_DEFAULT_HEADERS
from backend.shared.data_sources.celestrak import _OMM_REQUIRED_FIELDS
from backend.shared.data_sources.health import HEALTH_CACHE_SOURCE

if TYPE_CHECKING:
    import pandas as pd

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

CACHE_SOURCE = "spacetrack"
DEFAULT_CACHE_TTL = 21600  # 6h in seconds


@dataclass
class SpaceObject:
    """A tracked space object from Space-Track with OMM orbital data."""

    name: str
    norad_id: int
    intl_designator: str
    object_type: str
    country: str
    launch_date: str | None
    rcs_size: str | None
    omm: dict[str, Any] = field(default_factory=dict)
    epoch: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "norad_id": self.norad_id,
            "intl_designator": self.intl_designator,
            "object_type": self.object_type,
            "country": self.country,
            "launch_date": self.launch_date,
            "omm": self.omm,
            "rcs_size": self.rcs_size,
            "epoch": self.epoch.isoformat() if self.epoch else None,
        }


class SpaceTrackClient:
    """Async Space-Track.org API client."""

    _RETRYABLE_STATUS = (502, 503, 504)
    _MAX_RETRIES = 2
    _RETRY_DELAY = 1.0
    _MAX_IDS_PER_REQUEST = 200
    _CIRCUIT_BREAKER_THRESHOLD = 3
    _CIRCUIT_BREAKER_COOLDOWN = 60  # seconds

    # Rate limiting (Space-Track.org enforces ~30 req/min, ~300 req/hr;
    # we use conservative limits to avoid account suspension).
    _DAILY_REQUEST_LIMIT = 200
    _DAILY_WARNING_THRESHOLD = 180  # 90% -- log warning when approaching limit
    _MIN_REQUEST_INTERVAL = 300.0  # 5 minutes between requests

    def __init__(
        self,
        cache: RedisCache,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        settings = get_settings()
        self._cache = cache
        self.username = username or settings.spacetrack_user
        self.password = password or settings.spacetrack_password
        self.BASE_URL = settings.spacetrack_base_url
        self.LOGIN_URL = f"{self.BASE_URL}/ajaxauth/login"
        self._client: httpx.AsyncClient | None = None
        self._authenticated = False

    async def __aenter__(self) -> SpaceTrackClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def is_configured(self) -> bool:
        return bool(self.username and self.password)

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=60.0, headers=HTTP_DEFAULT_HEADERS)
        return self._client

    async def login(self) -> bool:
        if not self.is_configured():
            return False
        try:
            client = await self._get_client()
            resp = await client.post(
                self.LOGIN_URL,
                data={"identity": self.username, "password": self.password},
                timeout=30.0,
            )
            if resp.status_code == 200 and "Invalid" not in resp.text:
                self._authenticated = True
                return True
            return False
        except httpx.HTTPError:
            return False

    async def _ensure_auth(self) -> bool:
        if not self._authenticated:
            return await self.login()
        return True

    async def _check_circuit_breaker(self) -> None:
        """Raise RuntimeError if SpaceTrack is known-unhealthy (Redis health key)."""
        health_data = await self._cache.get(HEALTH_CACHE_SOURCE, "spacetrack")
        if health_data is not None and health_data.get("healthy") is False:
            error = health_data.get("error", "unknown")
            raise RuntimeError(f"SpaceTrack circuit breaker is open ({error})")

    async def _record_failure(self) -> None:
        """Track consecutive failures in Redis and open circuit if threshold reached."""
        state = await self._cache.get(HEALTH_CACHE_SOURCE, "spacetrack_failures") or {"count": 0}
        count = state["count"] + 1
        await self._cache.set(
            HEALTH_CACHE_SOURCE,
            "spacetrack_failures",
            {"count": count},
            ttl=self._CIRCUIT_BREAKER_COOLDOWN * 2,
        )
        if count >= self._CIRCUIT_BREAKER_THRESHOLD:
            await self._cache.set(
                HEALTH_CACHE_SOURCE,
                "spacetrack",
                {
                    "source": "spacetrack",
                    "healthy": False,
                    "latency_ms": None,
                    "last_checked": datetime.now(UTC).isoformat(),
                    "error": f"circuit_breaker ({count} consecutive failures)",
                },
                ttl=self._CIRCUIT_BREAKER_COOLDOWN,
            )
            logger.warning(
                "SpaceTrack circuit breaker OPEN after %d consecutive failures, cooldown %ds",
                count,
                self._CIRCUIT_BREAKER_COOLDOWN,
            )

    async def _force_open_circuit(self, reason: str) -> None:
        """Force-open the circuit breaker immediately (bypass failure counter).

        Used for critical situations like rate limit detection where we must
        stop all requests immediately without waiting for CIRCUIT_BREAKER_THRESHOLD.
        """
        await self._cache.set(
            HEALTH_CACHE_SOURCE,
            "spacetrack",
            {
                "source": "spacetrack",
                "healthy": False,
                "latency_ms": None,
                "last_checked": datetime.now(UTC).isoformat(),
                "error": reason,
            },
            ttl=self._CIRCUIT_BREAKER_COOLDOWN,
        )
        logger.error(
            "SpaceTrack circuit breaker FORCE-OPEN: %s",
            reason,
        )

    async def _record_success(self) -> None:
        """Reset failure counter in Redis on successful request."""
        await self._cache.set(
            HEALTH_CACHE_SOURCE,
            "spacetrack_failures",
            {"count": 0},
            ttl=self._CIRCUIT_BREAKER_COOLDOWN * 2,
        )

    async def _check_rate_limit(self) -> None:
        """Enforce daily request quota and minimum interval between requests.

        Uses raw Redis operations (fail-closed: if Redis is down, requests are
        blocked to avoid accidentally exceeding Space-Track limits).
        """
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        daily_key = f"spacetrack:rate:daily:{today}"
        last_key = "spacetrack:rate:last_request"

        # --- Daily counter ---
        try:
            count = await self._cache._redis.incr(daily_key)
            if count == 1:
                # First request of the day: set TTL to 86400s (24h)
                await self._cache._redis.expire(daily_key, 86400)
        except Exception as exc:
            raise RuntimeError(
                f"SpaceTrack rate limiter: Redis unavailable ({exc}), "
                "blocking request (fail-closed)"
            ) from exc

        if count > self._DAILY_REQUEST_LIMIT:
            # Decrement back since we won't actually make the request
            await self._cache._redis.decr(daily_key)
            raise RuntimeError(
                f"SpaceTrack daily request limit reached ({self._DAILY_REQUEST_LIMIT} requests). "
                f"Current count: {count}. Try again tomorrow."
            )

        if count >= self._DAILY_WARNING_THRESHOLD:
            logger.warning(
                "SpaceTrack daily quota approaching: %d/%d requests used",
                count,
                self._DAILY_REQUEST_LIMIT,
            )

        # --- Minimum interval between requests ---
        try:
            raw_ts = await self._cache._redis.get(last_key)
        except Exception as exc:
            raise RuntimeError(
                f"SpaceTrack rate limiter: Redis unavailable ({exc}), "
                "blocking request (fail-closed)"
            ) from exc

        if raw_ts is not None:
            last_ts = float(raw_ts)
            elapsed = time.time() - last_ts
            remaining = self._MIN_REQUEST_INTERVAL - elapsed
            if remaining > 0:
                logger.info(
                    "SpaceTrack rate limiter: waiting %.1fs before next request",
                    remaining,
                )
                await asyncio.sleep(remaining)

    async def _update_last_request_timestamp(self) -> None:
        """Record the timestamp of the last successful request."""
        last_key = "spacetrack:rate:last_request"
        try:
            await self._cache._redis.set(
                last_key, str(time.time()), ex=int(self._MIN_REQUEST_INTERVAL * 2)
            )
        except Exception:
            logger.warning("SpaceTrack rate limiter: failed to update last request timestamp")

    async def _request(self, url: str, timeout: float = 60.0) -> httpx.Response:
        """Authenticated GET with re-auth on 401/403 and retry on transient errors."""
        await self._check_circuit_breaker()
        await self._check_rate_limit()
        await self._ensure_auth()
        client = await self._get_client()

        reauth_attempted = False

        for attempt in range(self._MAX_RETRIES + 1):
            try:
                resp = await client.get(url, timeout=timeout)

                if resp.status_code in (401, 403) and not reauth_attempted:
                    reauth_attempted = True
                    self._authenticated = False
                    if not await self.login():
                        resp.raise_for_status()
                    resp = await client.get(url, timeout=timeout)

                # Rate limit detection: SpaceTrack returns HTTP 500 with
                # "rate limit" in the body when the account is throttled.
                # Must NOT retry -- force-open circuit breaker immediately.
                if resp.status_code == 500 and "rate limit" in resp.text.lower():
                    await self._force_open_circuit("rate_limit_exceeded")
                    raise RuntimeError("SpaceTrack rate limit exceeded (HTTP 500)")

                if resp.status_code in self._RETRYABLE_STATUS and attempt < self._MAX_RETRIES:
                    delay = self._RETRY_DELAY * 2**attempt
                    logger.warning(
                        "Space-Track returned %s, retrying (%s/%s) in %ss",
                        resp.status_code,
                        attempt + 1,
                        self._MAX_RETRIES,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue

                resp.raise_for_status()
                await self._record_success()
                await self._update_last_request_timestamp()
                return resp

            except (httpx.ConnectError, httpx.TimeoutException) as e:
                if attempt == self._MAX_RETRIES:
                    await self._record_failure()
                    raise
                delay = self._RETRY_DELAY * 2**attempt
                logger.warning(
                    "Space-Track request failed: %s, retrying (%s/%s) in %ss",
                    e,
                    attempt + 1,
                    self._MAX_RETRIES,
                    delay,
                )
                await asyncio.sleep(delay)

        raise RuntimeError(f"SpaceTrack request failed after {self._MAX_RETRIES + 1} attempts")

    async def fetch_tle_by_type(
        self,
        object_type: str = "DEBRIS",
        limit: int = 500,
        epoch_days: int = 30,
    ) -> list[SpaceObject]:
        if not await self._ensure_auth():
            logger.warning("SpaceTrack auth failed, returning empty results for %s", object_type)
            return []

        epoch_date = (datetime.now(UTC) - timedelta(days=epoch_days)).strftime("%Y-%m-%d")

        query_url = (
            f"{self.BASE_URL}/basicspacedata/query/class/gp/"
            f"OBJECT_TYPE/{object_type}/"
            f"EPOCH/%3E{epoch_date}/"
            f"orderby/NORAD_CAT_ID%20asc/"
            f"limit/{limit}/"
            f"format/json"
        )

        try:
            resp = await self._request(query_url)
            return self._parse_gp_response(resp.json())
        except (httpx.HTTPError, RuntimeError) as e:
            logger.error("Space-Track API request failed for type %s: %s", object_type, e)
            return []
        except (json.JSONDecodeError, KeyError) as e:
            logger.error("Failed to parse Space-Track response: %s", e)
            return []

    async def fetch_by_name_pattern(
        self,
        name_pattern: str,
        limit: int = 500,
        epoch_days: int = 30,
    ) -> list[SpaceObject]:
        """Fetch objects whose OBJECT_NAME matches a Space-Track pattern.

        Uses Space-Track's ``~~`` (starts-with) operator in the URL.
        Example: ``name_pattern="STARLINK~~"`` matches all Starlink satellites.
        """
        if not await self._ensure_auth():
            return []

        epoch_date = (datetime.now(UTC) - timedelta(days=epoch_days)).strftime("%Y-%m-%d")

        query_url = (
            f"{self.BASE_URL}/basicspacedata/query/class/gp/"
            f"OBJECT_NAME/{name_pattern}/"
            f"EPOCH/%3E{epoch_date}/"
            f"orderby/NORAD_CAT_ID%20asc/"
            f"limit/{limit}/"
            f"format/json"
        )

        try:
            resp = await self._request(query_url)
            return self._parse_gp_response(resp.json())
        except (httpx.HTTPError, RuntimeError) as e:
            logger.error("Space-Track name pattern query failed for '%s': %s", name_pattern, e)
            return []
        except (json.JSONDecodeError, KeyError) as e:
            logger.error("Failed to parse Space-Track name pattern response: %s", e)
            return []

    async def fetch_debris(self, limit: int = 1000) -> list[SpaceObject]:
        return await self.fetch_tle_by_type("DEBRIS", limit)

    async def fetch_rocket_bodies(self, limit: int = 500) -> list[SpaceObject]:
        return await self.fetch_tle_by_type("ROCKET BODY", limit)

    async def fetch_active_payloads(self, limit: int = 500) -> list[SpaceObject]:
        return await self.fetch_tle_by_type("PAYLOAD", limit)

    async def fetch_all_objects(
        self, limit_per_type: int = 300, total_timeout: float = 120.0
    ) -> list[SpaceObject]:
        # Single GP request via comprehensive catalog + client-side filtering (GH-520).
        # Replaces 3 sequential fetch_tle_by_type() calls that violated the
        # 1 req GP/hour SpaceTrack limit.
        object_types = ["PAYLOAD", "ROCKET BODY", "DEBRIS"]

        try:
            async with asyncio.timeout(total_timeout):
                catalog = await self.fetch_comprehensive_catalog(use_cache=True)
        except TimeoutError:
            logger.warning("fetch_all_objects timed out after %.0fs", total_timeout)
            return []

        # Client-side filtering by OBJECT_TYPE with per-type limit
        all_objects: list[SpaceObject] = []
        for obj_type in object_types:
            typed = [o for o in catalog if o.object_type == obj_type]
            all_objects.extend(typed[:limit_per_type])

        return all_objects

    async def _get_cached_catalog(
        self, cache_key: str, *, allow_stale: bool = False
    ) -> list[SpaceObject] | None:
        """Read catalog from cache. Returns None on miss."""
        cached = await self._cache.get(CACHE_SOURCE, cache_key, allow_stale=allow_stale)
        return _reconstruct_objects(cached) if cached else None

    async def _write_catalog_cache(self, objects: list[SpaceObject], cache_key: str) -> None:
        """Persist catalog to cache."""
        await self._cache.set(
            CACHE_SOURCE,
            cache_key,
            [o.to_dict() for o in objects],
            ttl=DEFAULT_CACHE_TTL,
        )

    async def fetch_comprehensive_catalog(
        self,
        use_cache: bool = True,
        force_refresh: bool = False,
        epoch_days: int = 30,
    ) -> list[SpaceObject]:
        """Fetch all objects with Redis caching."""
        cache_key = "comprehensive_catalog"

        if use_cache and not force_refresh:
            cached = await self._get_cached_catalog(cache_key)
            if cached is not None:
                return cached

        if not await self._ensure_auth():
            return await self._get_cached_catalog(cache_key, allow_stale=True) or []

        epoch_date = (datetime.now(UTC) - timedelta(days=epoch_days)).strftime("%Y-%m-%d")

        query_url = (
            f"{self.BASE_URL}/basicspacedata/query/class/gp/"
            f"EPOCH/%3E{epoch_date}/"
            f"orderby/NORAD_CAT_ID%20asc/"
            f"format/json"
        )

        try:
            resp = await self._request(query_url)
            objects = self._parse_gp_response(resp.json())
            await self._write_catalog_cache(objects, cache_key)
            return objects
        except (httpx.HTTPError, json.JSONDecodeError, KeyError, RuntimeError) as e:
            logger.warning("Space-Track fetch_all failed: %s", e)
            return await self._get_cached_catalog(cache_key, allow_stale=True) or []

    async def fetch_by_norad_ids(self, norad_ids: list[int]) -> list[SpaceObject]:
        if not await self._ensure_auth():
            logger.warning("SpaceTrack auth failed, returning empty results for NORAD ID lookup")
            return []

        valid_ids = [i for i in norad_ids if i > 0]
        if not valid_ids:
            return []

        all_objects: list[SpaceObject] = []
        for i in range(0, len(valid_ids), self._MAX_IDS_PER_REQUEST):
            batch = valid_ids[i : i + self._MAX_IDS_PER_REQUEST]
            ids_str = ",".join(str(nid) for nid in batch)
            query_url = (
                f"{self.BASE_URL}/basicspacedata/query/class/gp/NORAD_CAT_ID/{ids_str}/format/json"
            )
            try:
                resp = await self._request(query_url, timeout=30.0)
                all_objects.extend(self._parse_gp_response(resp.json()))
            except (httpx.HTTPError, RuntimeError) as e:
                logger.error("Space-Track fetch by NORAD IDs failed (batch %s): %s", i, e)
            except (json.JSONDecodeError, KeyError) as e:
                logger.error("Failed to parse NORAD IDs response: %s", e)

        return all_objects

    def _parse_gp_response(self, data: list[dict[str, Any]]) -> list[SpaceObject]:
        objects: list[SpaceObject] = []
        skipped = 0
        for item in data:
            try:
                norad_id_raw = item.get("NORAD_CAT_ID")
                if norad_id_raw is None or int(norad_id_raw) <= 0:
                    continue

                missing = _OMM_REQUIRED_FIELDS - item.keys()
                if missing:
                    logger.warning(
                        "GP entry NORAD %s missing OMM fields: %s", norad_id_raw, missing
                    )
                    skipped += 1
                    continue

                epoch_str = item.get("EPOCH", "")
                epoch = None
                if epoch_str:
                    with contextlib.suppress(ValueError):
                        epoch = datetime.fromisoformat(epoch_str.replace("Z", "+00:00"))

                objects.append(
                    SpaceObject(
                        name=item.get("OBJECT_NAME", "UNKNOWN"),
                        norad_id=int(norad_id_raw),
                        intl_designator=item.get("OBJECT_ID", ""),
                        object_type=item.get("OBJECT_TYPE", "UNKNOWN"),
                        country=item.get("COUNTRY_CODE", ""),
                        launch_date=item.get("LAUNCH_DATE", ""),
                        rcs_size=item.get("RCS_SIZE", ""),
                        omm=item,
                        epoch=epoch,
                    )
                )
            except (ValueError, KeyError) as e:
                skipped += 1
                logger.debug("Skipping malformed GP entry: %s", e)
                continue
        if skipped:
            logger.warning("Skipped %d/%d malformed GP entries", skipped, len(data))
        return objects


def _reconstruct_objects(data: list[dict[str, Any]] | None) -> list[SpaceObject]:
    """Reconstruct SpaceObject list from cached dicts."""
    if not data:
        return []
    objects = []
    for item in data:
        if "omm" not in item:
            continue
        epoch = None
        if item.get("epoch"):
            with contextlib.suppress(ValueError, TypeError):
                epoch = datetime.fromisoformat(item["epoch"])
        objects.append(
            SpaceObject(
                name=item["name"],
                norad_id=item["norad_id"],
                intl_designator=item["intl_designator"],
                object_type=item["object_type"],
                country=item["country"],
                launch_date=item.get("launch_date"),
                rcs_size=item.get("rcs_size"),
                omm=item["omm"],
                epoch=epoch,
            )
        )
    return objects


def objects_to_dataframe(objects: list[SpaceObject]) -> pd.DataFrame:
    """Convert SpaceObject list to DataFrame."""
    import pandas as pd

    if not objects:
        return pd.DataFrame()
    return pd.DataFrame([o.to_dict() for o in objects])

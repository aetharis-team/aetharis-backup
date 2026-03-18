"""Space-Track.org API client with async httpx and Redis caching.

Ported from App-RefactorV3/src/services/data_sources/spacetrack.py.
Key changes: httpx async instead of requests sync, RedisCache instead of JSON files.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx

from backend.core.config import get_settings

if TYPE_CHECKING:
    import pandas as pd

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

CACHE_SOURCE = "spacetrack"
DEFAULT_CACHE_TTL = 21600  # 6h in seconds


@dataclass
class SpaceObject:
    """A tracked space object from Space-Track."""

    name: str
    norad_id: int
    intl_designator: str
    object_type: str
    country: str
    launch_date: str | None
    tle_line1: str
    tle_line2: str
    rcs_size: str | None
    epoch: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "norad_id": self.norad_id,
            "intl_designator": self.intl_designator,
            "object_type": self.object_type,
            "country": self.country,
            "launch_date": self.launch_date,
            "tle_line1": self.tle_line1,
            "tle_line2": self.tle_line2,
            "rcs_size": self.rcs_size,
            "epoch": self.epoch.isoformat() if self.epoch else None,
        }


def validate_tle_line(line: str) -> bool:
    """Validate a TLE line checksum."""
    if len(line) != 69:
        return False
    try:
        expected = int(line[68])
    except ValueError:
        return False
    checksum = 0
    for ch in line[:68]:
        if ch.isdigit():
            checksum += int(ch)
        elif ch == "-":
            checksum += 1
    return (checksum % 10) == expected


class SpaceTrackClient:
    """Async Space-Track.org API client."""

    _RETRYABLE_STATUS = (502, 503, 504)
    _MAX_RETRIES = 2
    _RETRY_DELAY = 1.0
    _MAX_IDS_PER_REQUEST = 200
    _CIRCUIT_BREAKER_THRESHOLD = 3
    _CIRCUIT_BREAKER_COOLDOWN = 60  # seconds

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
        self._consecutive_failures = 0
        self._circuit_open_until: datetime | None = None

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
            self._client = httpx.AsyncClient(timeout=60.0)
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

    def _check_circuit_breaker(self) -> None:
        """Raise RuntimeError if circuit breaker is open (service recently failed)."""
        if self._circuit_open_until is not None and datetime.now(UTC) < self._circuit_open_until:
            raise RuntimeError(
                "SpaceTrack circuit breaker is open; "
                f"retry after {self._circuit_open_until.isoformat()}"
            )

    def _record_failure(self) -> None:
        """Track consecutive failures and open circuit breaker if threshold reached."""
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._CIRCUIT_BREAKER_THRESHOLD:
            self._circuit_open_until = datetime.now(UTC) + timedelta(
                seconds=self._CIRCUIT_BREAKER_COOLDOWN
            )
            logger.warning(
                "SpaceTrack circuit breaker OPEN after %d consecutive failures, cooldown %ds",
                self._consecutive_failures,
                self._CIRCUIT_BREAKER_COOLDOWN,
            )

    def _record_success(self) -> None:
        """Reset failure counter and close circuit breaker on success."""
        self._consecutive_failures = 0
        self._circuit_open_until = None

    async def _request(self, url: str, timeout: float = 60.0) -> httpx.Response:
        """Authenticated GET with re-auth on 401/403 and retry on transient errors."""
        self._check_circuit_breaker()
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

                if resp.status_code in self._RETRYABLE_STATUS and attempt < self._MAX_RETRIES:
                    delay = self._RETRY_DELAY * 2**attempt
                    logger.warning(
                        f"Space-Track returned {resp.status_code}, "
                        f"retrying ({attempt + 1}/{self._MAX_RETRIES}) in {delay}s"
                    )
                    await asyncio.sleep(delay)
                    continue

                resp.raise_for_status()
                self._record_success()
                return resp

            except (httpx.ConnectError, httpx.TimeoutException) as e:
                if attempt == self._MAX_RETRIES:
                    self._record_failure()
                    raise
                delay = self._RETRY_DELAY * 2**attempt
                logger.warning(
                    f"Space-Track request failed: {e}, "
                    f"retrying ({attempt + 1}/{self._MAX_RETRIES}) in {delay}s"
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
        except httpx.HTTPError as e:
            logger.error(f"Space-Track API request failed for type {object_type}: {e}")
            return []
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to parse Space-Track response: {e}")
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
        except httpx.HTTPError as e:
            logger.error(f"Space-Track name pattern query failed for '{name_pattern}': {e}")
            return []
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to parse Space-Track name pattern response: {e}")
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
        async def _fetch(obj_type: str) -> list[SpaceObject]:
            return await self.fetch_tle_by_type(obj_type, limit_per_type)

        try:
            results = await asyncio.wait_for(
                asyncio.gather(
                    _fetch("PAYLOAD"),
                    _fetch("ROCKET BODY"),
                    _fetch("DEBRIS"),
                    return_exceptions=True,
                ),
                timeout=total_timeout,
            )
        except TimeoutError:
            logger.warning("fetch_all_objects timed out after %.0fs", total_timeout)
            return []

        all_objects: list[SpaceObject] = []
        for i, result in enumerate(results):
            if isinstance(result, BaseException):
                logger.warning("fetch_all_objects: type %d failed: %s", i, result)
            else:
                all_objects.extend(result)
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
        except (httpx.HTTPError, json.JSONDecodeError, KeyError) as e:
            logger.warning("Space-Track fetch_all failed: %s", e)
            return await self._get_cached_catalog(cache_key, allow_stale=True) or []

    async def fetch_by_norad_ids(self, norad_ids: list[int]) -> list[SpaceObject]:
        if not await self._ensure_auth():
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
            except httpx.HTTPError as e:
                logger.error(f"Space-Track fetch by NORAD IDs failed (batch {i}): {e}")
            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"Failed to parse NORAD IDs response: {e}")

        return all_objects

    def _parse_gp_response(self, data: list[dict[str, Any]]) -> list[SpaceObject]:
        objects: list[SpaceObject] = []
        for item in data:
            try:
                tle1 = item.get("TLE_LINE1", "")
                tle2 = item.get("TLE_LINE2", "")
                if not tle1 or not tle2:
                    continue
                if not validate_tle_line(tle1) or not validate_tle_line(tle2):
                    logger.warning(
                        f"Invalid TLE checksum for NORAD {item.get('NORAD_CAT_ID', '?')}, skipping"
                    )
                    continue

                epoch_str = item.get("EPOCH", "")
                epoch = None
                if epoch_str:
                    with contextlib.suppress(ValueError):
                        epoch = datetime.fromisoformat(epoch_str.replace("Z", "+00:00"))

                norad_id_raw = item.get("NORAD_CAT_ID")
                if norad_id_raw is None or int(norad_id_raw) <= 0:
                    continue

                objects.append(
                    SpaceObject(
                        name=item.get("OBJECT_NAME", "UNKNOWN"),
                        norad_id=int(norad_id_raw),
                        intl_designator=item.get("OBJECT_ID", ""),
                        object_type=item.get("OBJECT_TYPE", "UNKNOWN"),
                        country=item.get("COUNTRY_CODE", ""),
                        launch_date=item.get("LAUNCH_DATE", ""),
                        tle_line1=tle1,
                        tle_line2=tle2,
                        rcs_size=item.get("RCS_SIZE", ""),
                        epoch=epoch,
                    )
                )
            except (ValueError, KeyError):
                continue
        return objects


def _reconstruct_objects(data: list[dict[str, Any]] | None) -> list[SpaceObject]:
    """Reconstruct SpaceObject list from cached dicts."""
    if not data:
        return []
    objects = []
    for item in data:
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
                tle_line1=item["tle_line1"],
                tle_line2=item["tle_line2"],
                rcs_size=item.get("rcs_size"),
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

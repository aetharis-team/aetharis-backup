"""Health checking for external data sources (SpaceTrack, Celestrak, VizieR)."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import httpx

from backend.core.config import get_settings
from backend.shared.data_sources import HTTP_DEFAULT_HEADERS

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

HEALTH_CACHE_SOURCE = "health"
HEALTH_CACHE_TTL = 300  # 5 minutes
CELESTRAK_HEALTH_TTL = (
    1800  # 30 minutes default -- overridden by settings.celestrak_health_check_ttl
)
CELESTRAK_DATA_SOURCE = "celestrak"
CELESTRAK_DATA_KEY = "stations"

SPACETRACK_LOGIN_URL = "https://www.space-track.org/ajaxauth/login"  # SpaceTrack login endpoint
CELESTRAK_BASE_URL = "https://celestrak.org/NORAD/elements/gp.php"  # Celestrak GP data
VIZIER_TAP_URL = "https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync"  # VizieR TAP service

CHECK_TIMEOUT = 10.0  # seconds
VIZIER_TIMEOUT = 20.0  # VizieR TAP service typically responds in ~13s


@dataclass
class HealthStatus:
    """Result of a data-source health check."""

    source: str
    healthy: bool
    latency_ms: float | None
    last_checked: datetime
    error: str | None = None
    bandwidth_today_mb: float | None = None

    def to_dict(self) -> dict:
        d = {
            "source": self.source,
            "healthy": self.healthy,
            "latency_ms": self.latency_ms,
            "last_checked": self.last_checked.isoformat(),
            "error": self.error,
        }
        if self.bandwidth_today_mb is not None:
            d["bandwidth_today_mb"] = self.bandwidth_today_mb
        return d

    @classmethod
    def from_dict(cls, data: dict) -> HealthStatus:
        return cls(
            source=data["source"],
            healthy=data["healthy"],
            latency_ms=data["latency_ms"],
            last_checked=datetime.fromisoformat(data["last_checked"]),
            error=data.get("error"),
            bandwidth_today_mb=data.get("bandwidth_today_mb"),
        )


class DataSourceHealthChecker:
    """Check reachability of external data sources with cached results."""

    def __init__(self, cache: RedisCache) -> None:
        self._cache = cache

    async def check_spacetrack(self) -> HealthStatus:
        """Check SpaceTrack by attempting a login (or connection test)."""
        cached = await self._get_cached("spacetrack")
        if cached is not None:
            return cached

        settings = get_settings()
        if not settings.spacetrack_user or not settings.spacetrack_password:
            result = HealthStatus(
                source="spacetrack",
                healthy=False,
                latency_ms=None,
                last_checked=datetime.now(UTC),
                error="non_configure",
            )
            await self._set_cached("spacetrack", result)
            return result

        start = time.monotonic()
        try:
            async with httpx.AsyncClient(
                timeout=CHECK_TIMEOUT, headers=HTTP_DEFAULT_HEADERS
            ) as client:
                resp = await client.post(
                    SPACETRACK_LOGIN_URL,
                    data={
                        "identity": settings.spacetrack_user or "",
                        "password": settings.spacetrack_password or "",
                    },
                )
                latency = (time.monotonic() - start) * 1000
                if resp.status_code == 200:
                    if "Failed" in resp.text or "Invalid" in resp.text:
                        healthy = False
                        error = "invalid_credentials"
                    else:
                        healthy = True
                        error = None
                else:
                    healthy = False
                    error = f"HTTP {resp.status_code}"
        except Exception as exc:
            latency = (time.monotonic() - start) * 1000
            healthy = False
            error = str(exc) or type(exc).__name__

        result = HealthStatus(
            source="spacetrack",
            healthy=healthy,
            latency_ms=round(latency, 1),
            last_checked=datetime.now(UTC),
            error=error,
        )
        await self._set_cached("spacetrack", result)
        return result

    async def _get_bandwidth_mb(self) -> float | None:
        """Read today's CelesTrak bandwidth from the BandwidthTracker (best-effort)."""
        try:
            from backend.shared.data_sources.bandwidth import BandwidthTracker

            settings = get_settings()
            tracker = BandwidthTracker(
                redis=self._cache._redis,
                warn_mb=settings.celestrak_bw_warn_mb,
                error_mb=settings.celestrak_bw_error_mb,
            )
            return await tracker.get_today_mb()
        except Exception:
            logger.debug("Could not read CelesTrak bandwidth")
            return None

    async def check_celestrak(self) -> HealthStatus:
        """Check Celestrak -- cache-first : données Redis, puis fallback HTTP.

        1. Si le health cache est peuplé (30min), le retourner directement.
        2. Si le cache données CelesTrak (6h) est peuplé, CelesTrak est up
           sans nécessiter de requête HTTP.
        3. Sinon, faire un GET HTTP et valider le contenu GP JSON.

        Enrichit la réponse avec la bande passante CelesTrak du jour.
        """
        cached = await self._get_cached("celestrak")
        if cached is not None:
            # Refresh bandwidth even on cache hit (lightweight Redis GET)
            cached.bandwidth_today_mb = await self._get_bandwidth_mb()
            return cached

        # Cache-first : données Redis déjà présentes -> CelesTrak est opérationnel
        data_cached = await self._cache.get(CELESTRAK_DATA_SOURCE, CELESTRAK_DATA_KEY)
        if data_cached is not None:
            result = HealthStatus(
                source="celestrak",
                healthy=True,
                latency_ms=None,
                last_checked=datetime.now(UTC),
                error=None,
                bandwidth_today_mb=await self._get_bandwidth_mb(),
            )
            health_ttl = get_settings().celestrak_health_check_ttl
            await self._set_cached("celestrak", result, ttl=health_ttl)
            return result

        # Fallback HTTP
        start = time.monotonic()
        try:
            url = f"{CELESTRAK_BASE_URL}?GROUP=stations&FORMAT=json"
            settings = get_settings()
            async with httpx.AsyncClient(
                timeout=CHECK_TIMEOUT,
                headers=HTTP_DEFAULT_HEADERS,
                proxy=settings.celestrak_proxy_url,
            ) as client:
                resp = await client.get(url)
                latency = (time.monotonic() - start) * 1000
                if resp.status_code == 429:
                    healthy = False
                    error = "rate_limited"
                elif resp.status_code == 403:
                    healthy = False
                    error = "access_denied"
                elif resp.status_code == 401:
                    healthy = False
                    error = "unauthorized"
                elif resp.status_code >= 500:
                    healthy = False
                    error = f"HTTP {resp.status_code}"
                elif "NORAD_CAT_ID" not in resp.text:
                    healthy = False
                    error = "no_satellite_data"
                else:
                    healthy = True
                    error = None
        except Exception as exc:
            latency = (time.monotonic() - start) * 1000
            healthy = False
            error = str(exc) or type(exc).__name__

        result = HealthStatus(
            source="celestrak",
            healthy=healthy,
            latency_ms=round(latency, 1),
            last_checked=datetime.now(UTC),
            error=error,
            bandwidth_today_mb=await self._get_bandwidth_mb(),
        )
        health_ttl = get_settings().celestrak_health_check_ttl
        await self._set_cached("celestrak", result, ttl=health_ttl)
        return result

    async def check_vizier(self) -> HealthStatus:
        """Check VizieR with a tiny TAP query."""
        cached = await self._get_cached("vizier")
        if cached is not None:
            return cached

        start = time.monotonic()
        try:
            async with httpx.AsyncClient(
                timeout=VIZIER_TIMEOUT, headers=HTTP_DEFAULT_HEADERS
            ) as client:
                resp = await client.get(
                    VIZIER_TAP_URL,
                    params={
                        "REQUEST": "doQuery",
                        "LANG": "ADQL",
                        "QUERY": "SELECT TOP 1 * FROM TAP_SCHEMA.tables",
                    },
                )
                latency = (time.monotonic() - start) * 1000
                healthy = resp.status_code == 200
                error = None if healthy else f"HTTP {resp.status_code}"
        except Exception as exc:
            latency = (time.monotonic() - start) * 1000
            healthy = False
            error = str(exc) or type(exc).__name__

        result = HealthStatus(
            source="vizier",
            healthy=healthy,
            latency_ms=round(latency, 1),
            last_checked=datetime.now(UTC),
            error=error,
        )
        await self._set_cached("vizier", result)
        return result

    async def check_all(self) -> list[HealthStatus]:
        """Check all three sources concurrently."""
        return list(
            await asyncio.gather(
                self.check_spacetrack(),
                self.check_celestrak(),
                self.check_vizier(),
            )
        )

    # -- Cache helpers ---------------------------------------------------------

    async def _get_cached(self, source: str) -> HealthStatus | None:
        data = await self._cache.get(HEALTH_CACHE_SOURCE, source)
        if data is not None:
            return HealthStatus.from_dict(data)
        return None

    async def _set_cached(
        self, source: str, status: HealthStatus, ttl: int = HEALTH_CACHE_TTL
    ) -> None:
        await self._cache.set(HEALTH_CACHE_SOURCE, source, status.to_dict(), ttl=ttl)

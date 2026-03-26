"""Orbital data fetching and filtering -- I/O layer for launch risk.

Extracted from RiskService (F-329, F-331).
Handles SGP4 propagation, TLE fetching, SpaceTrack integration.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from backend.core.exceptions import ServiceUnavailableError
from backend.modules.launch_risk.config import ALTITUDE_MARGIN_KM
from backend.modules.launch_risk.schemas import CelestrakStatusSchema, SpaceTrackStatusSchema
from backend.shared.data_sources.celestrak import SATELLITE_CATEGORIES
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.data_sources.spacetrack import SpaceTrackClient
from backend.shared.orbital.calculations import detect_object_type
from backend.shared.orbital.propagator import _create_satrec, datetime_to_jd, teme_to_geodetic

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


class OrbitalDataService:
    """Fetch and filter orbital data (SGP4, OMM, SpaceTrack)."""

    def __init__(self, db: AsyncSession, cache: RedisCache) -> None:
        self._db = db
        self._cache = cache
        self._repo = SatelliteRepository(db)

    # -- SGP4 propagation -----------------------------------------------------

    @staticmethod
    def get_satellite_position(
        omm_fields: dict[str, Any], dt: datetime
    ) -> tuple[float, float, float] | None:
        """Propagate OMM elements to get (lat, lon, alt_km) at a given time via SGP4."""
        try:
            sat = _create_satrec(omm_fields)
            jd, fr = datetime_to_jd(dt)
            e, r, _v = sat.sgp4(jd, fr)
            if e != 0:
                return None
            return teme_to_geodetic(r, dt)
        except (ValueError, RuntimeError, TypeError, AttributeError, KeyError) as exc:
            logger.warning(
                "SGP4 propagation failed for NORAD %s: %s",
                omm_fields.get("NORAD_CAT_ID", "?"),
                exc,
            )
            return None

    # -- TLE fetch + filter ---------------------------------------------------

    async def fetch_and_filter_orbital_data(
        self,
        orbit_details: dict[str, Any],
        launch_dt: datetime,
        *,
        limit: int = 200,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Fetch satellite data from local DB and filter/propagate to the target altitude band.

        Returns (space_objects, data_warnings).
        """
        data_warnings: list[str] = []
        try:
            catalog_entries = await self._repo.get_by_category("active", limit=limit)

            if not catalog_entries:
                total = await self._repo.count()
                if total == 0:
                    await self._bootstrap()
                    catalog_entries = await self._repo.get_by_category("active", limit=limit)

            if not catalog_entries:
                data_warnings.append("Satellite data unavailable: no data returned")
                return [], data_warnings

            satellites = [entry.to_satellite() for entry in catalog_entries]

            f_alt_min = orbit_details["alt_min"]
            f_alt_max = orbit_details["alt_max"]

            def _propagate_all() -> list[dict[str, Any]]:
                results: list[dict[str, Any]] = []
                for sat in satellites:
                    pos = OrbitalDataService.get_satellite_position(sat.omm, launch_dt)
                    if pos is None:
                        continue
                    lat, lon, alt_km = pos
                    if (
                        (f_alt_min - ALTITUDE_MARGIN_KM)
                        <= alt_km
                        <= (f_alt_max + ALTITUDE_MARGIN_KM)
                    ):
                        obj = sat.to_dict()
                        obj["alt_km"] = round(alt_km, 1)
                        obj["lat"] = round(lat, 4)
                        obj["lon"] = round(lon, 4)
                        if not obj.get("object_type"):
                            obj["object_type"] = detect_object_type(sat.name)
                        results.append(obj)
                return results

            loop = asyncio.get_running_loop()
            space_objects = await loop.run_in_executor(None, _propagate_all)
            return space_objects, data_warnings
        except (ServiceUnavailableError, KeyError, OSError) as exc:
            logger.error(
                "Failed to fetch/propagate satellite data: orbit=%s launch_dt=%s error=%s",
                orbit_details.get("name", "?"),
                launch_dt,
                exc,
                exc_info=True,
            )
            data_warnings.append(f"Satellite data unavailable: {exc}")
            return [], data_warnings

    async def filter_orbital_objects(
        self,
        *,
        alt_min: float,
        alt_max: float,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """Fetch from local DB and filter objects by altitude (for orbital-data endpoint).

        Uses SGP4 propagation (same as fetch_and_filter_orbital_data) for consistent
        altitude computation across endpoints.
        """
        from datetime import UTC, datetime

        try:
            catalog_entries = await self._repo.get_by_category("active", limit=limit)
        except (ServiceUnavailableError, KeyError, OSError) as exc:
            logger.error(
                "Failed to fetch satellite data: alt=[%s,%s] error=%s",
                alt_min,
                alt_max,
                exc,
                exc_info=True,
            )
            return []

        satellites = [entry.to_satellite() for entry in catalog_entries]
        now = datetime.now(UTC)

        def _propagate_and_filter() -> list[dict[str, Any]]:
            filtered: list[dict[str, Any]] = []
            for sat in satellites:
                pos = OrbitalDataService.get_satellite_position(sat.omm, now)
                if pos is None:
                    continue
                lat, lon, alt_km = pos
                if (alt_min - ALTITUDE_MARGIN_KM) <= alt_km <= (alt_max + ALTITUDE_MARGIN_KM):
                    obj = sat.to_dict()
                    obj["alt_km"] = round(alt_km, 1)
                    obj["lat"] = round(lat, 4)
                    obj["lon"] = round(lon, 4)
                    if not obj.get("object_type"):
                        obj["object_type"] = detect_object_type(sat.name)
                    filtered.append(obj)
            return filtered

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _propagate_and_filter)

    async def _bootstrap(self) -> None:
        """If the local catalog is empty (first boot), populate from API."""
        from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

        await ensure_catalog_populated(self._db, self._cache)

    # -- TLE categories -------------------------------------------------------

    async def get_tle_by_category(
        self, category: str, limit: int, *, offset: int = 0
    ) -> dict[str, Any]:
        """Fetch satellite data for a category from the local catalog."""
        try:
            catalog_entries = await self._repo.get_by_category(category, limit=limit, offset=offset)
        except Exception as exc:  # Broad: SQLAlchemy errors are varied; convert all to 503
            logger.error("Failed to fetch satellite data for %s: %s", category, exc, exc_info=True)
            raise ServiceUnavailableError("Satellite data temporarily unavailable") from exc
        satellites = [entry.to_satellite() for entry in catalog_entries]
        return {
            "category": category,
            "count": len(satellites),
            "satellites": [s.to_dict() for s in satellites],
        }

    # -- SpaceTrack -----------------------------------------------------------

    def get_spacetrack_status(self) -> dict[str, Any]:
        """Check SpaceTrack API availability."""
        try:
            client = SpaceTrackClient(cache=self._cache)
            return {"available": client.is_configured()}
        except Exception:  # Broad: best-effort status check, any failure = unavailable
            logger.warning("SpaceTrack status check failed", exc_info=True)
            return {"available": False}

    async def get_spacetrack_objects(self, *, limit: int = 200) -> dict[str, Any]:
        """Fetch tracked objects from SpaceTrack."""
        from backend.shared.schemas import DataProvenance

        async with SpaceTrackClient(cache=self._cache) as client:
            if not client.is_configured():
                raise ServiceUnavailableError("SpaceTrack API not configured")
            try:
                objects = await client.fetch_all_objects(limit_per_type=limit)
            except Exception as exc:  # Broad: external API boundary, convert all to 503
                logger.error("Failed to fetch SpaceTrack objects: %s", exc, exc_info=True)
                raise ServiceUnavailableError("SpaceTrack service unavailable") from exc
            provenance = DataProvenance(
                source="spacetrack",
                fetched_at=None,
                cache_age_seconds=None,
                is_stale=False,
            )
            return {
                "count": len(objects),
                "objects": [o.to_dict() for o in objects],
                "provenance": provenance.model_dump(mode="json"),
            }

    # -- Data sources status --------------------------------------------------

    async def get_data_sources_status(
        self,
    ) -> dict[str, CelestrakStatusSchema | SpaceTrackStatusSchema]:
        """Status of all external data sources (uses real health checks)."""
        from backend.shared.data_sources.health import DataSourceHealthChecker

        checker = DataSourceHealthChecker(self._cache)
        try:
            celestrak_health = await checker.check_celestrak()
            celestrak_info = CelestrakStatusSchema(
                available=celestrak_health.healthy,
                categories=len(SATELLITE_CATEGORIES),
            )
        except Exception:  # Broad: best-effort health check, any failure = unavailable
            logger.warning("CelesTrak health check failed", exc_info=True)
            celestrak_info = CelestrakStatusSchema(available=False, categories=0)
        try:
            client = SpaceTrackClient(cache=self._cache)
            spacetrack_info = SpaceTrackStatusSchema(available=client.is_configured())
        except Exception:  # Broad: best-effort health check, any failure = unavailable
            logger.warning("SpaceTrack status check failed", exc_info=True)
            spacetrack_info = SpaceTrackStatusSchema(available=False)
        return {"celestrak": celestrak_info, "spacetrack": spacetrack_info}

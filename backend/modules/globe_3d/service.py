"""Globe3DService -- CZML generation, orbital ops, saved views and tracking."""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, NotFoundError, ServiceUnavailableError
from backend.modules.globe_3d.models import SavedView, TrackedObject
from backend.modules.globe_3d.schemas import (
    CZMLResponse,
    GroundTrackPoint,
    GroundTrackResponse,
    OrbitalInfoResponse,
    VisibilityResponse,
)
from backend.modules.launch_risk.risk_calculator import detect_object_type
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.orbital.calculations import get_orbit_info
from backend.shared.orbital.czml import generate_czml
from backend.shared.orbital.czml_precomputer import CZMLPrecomputer
from backend.shared.orbital.propagator import check_visibility, propagate_batch, propagate_orbit

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.globe_3d.schemas import (
        SavedViewCreate,
        SavedViewUpdate,
        TrackedObjectCreate,
        TrackedObjectUpdate,
    )
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


class Globe3DService:
    """Service layer for 3D globe visualization."""

    def __init__(self, db: AsyncSession, cache: RedisCache) -> None:
        self._db = db
        self._cache = cache
        self._repo = SatelliteRepository(db)

    # -- CZML / Orbital -------------------------------------------------------

    async def _fetch_satellites(
        self,
        norad_ids: list[int] | None = None,
        category: str | None = None,
    ) -> list[Any]:
        """Fetch satellites from the local PostgreSQL catalog."""
        if category:
            catalog_entries = await self._repo.get_by_category(category, limit=10_000)
        elif norad_ids:
            catalog_entries = await self._repo.get_by_norad_ids(norad_ids)
        else:
            return []

        if not catalog_entries:
            total = await self._repo.count()
            if total == 0:
                await self._bootstrap()
                if category:
                    catalog_entries = await self._repo.get_by_category(category, limit=10_000)
                elif norad_ids:
                    catalog_entries = await self._repo.get_by_norad_ids(norad_ids)

        satellites = [entry.to_satellite() for entry in catalog_entries]

        if norad_ids:
            found_ids = {s.norad_id for s in satellites}
            for nid in norad_ids:
                if nid not in found_ids:
                    logger.warning("Satellite not found for NORAD ID %d, skipping", nid)

        return satellites

    async def _bootstrap(self) -> None:
        """If the local catalog is empty (first boot), populate from API."""
        from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

        await ensure_catalog_populated(self._db, self._cache)

    async def _try_serve_from_cache(
        self,
        category: str | None,
        norad_ids: list[int] | None,
        object_type: str | None,
        altitude_min: float | None,
        altitude_max: float | None,
        max_objects: int,
    ) -> CZMLResponse | None:
        """Return pre-computed CZML from Redis if eligible (category-only, no filters)."""
        if not (
            category
            and not norad_ids
            and not object_type
            and altitude_min is None
            and altitude_max is None
        ):
            return None

        cached = await self._cache.get(CZMLPrecomputer.CACHE_SOURCE, category)
        if cached is None:
            return None

        czml = cached["czml"]
        count = cached["object_count"]
        if count <= max_objects:
            return CZMLResponse(czml=czml, object_count=count)
        return None

    @staticmethod
    def _apply_filters(
        satellites: list[Any],
        object_type: str | None,
        altitude_min: float | None,
        altitude_max: float | None,
        max_objects: int,
    ) -> list[Any]:
        """Apply object_type, altitude, and max_objects filters to a satellite list."""
        if object_type:
            satellites = [
                s
                for s in satellites
                if (getattr(s, "object_type", None) or detect_object_type(s.name)).upper()
                == object_type.upper()
            ]

        if altitude_min is not None or altitude_max is not None:
            satellites = Globe3DService._apply_altitude_filter(
                satellites, altitude_min, altitude_max
            )

        if len(satellites) > max_objects:
            satellites = satellites[:max_objects]

        return satellites

    async def generate_czml(
        self,
        norad_ids: list[int] | None = None,
        category: str | None = None,
        propagation_minutes: int = 90,
        step_seconds: int = 60,
        max_objects: int = 500,
        altitude_min: float | None = None,
        altitude_max: float | None = None,
        object_type: str | None = None,
    ) -> CZMLResponse:
        """Generate CZML data for Cesium visualization.

        For category requests, checks the pre-computed CZML cache first (instant).
        Falls back to PostgreSQL + on-demand propagation if cache misses.
        """
        cached = await self._try_serve_from_cache(
            category, norad_ids, object_type, altitude_min, altitude_max, max_objects
        )
        if cached is not None:
            return cached

        satellites = await self._fetch_satellites(norad_ids, category)
        satellites = self._apply_filters(
            satellites, object_type, altitude_min, altitude_max, max_objects
        )

        if not satellites:
            return CZMLResponse(
                czml=[
                    {
                        "id": "document",
                        "name": "Satellites",
                        "version": "1.0",
                    }
                ],
                object_count=0,
            )

        hours_ahead = propagation_minutes / 60.0
        hours_ahead_ceil = math.ceil(hours_ahead) or 1
        step_minutes = step_seconds / 60.0
        step_minutes_int = max(1, int(step_minutes))

        try:
            sat_dicts, failed_count = await self._propagate_satellites(
                satellites, hours_ahead_ceil, step_minutes_int
            )
        except ServiceUnavailableError:
            return CZMLResponse(
                czml=[{"id": "document", "name": "Satellites", "version": "1.0"}],
                object_count=0,
                warnings=[f"{len(satellites)}/{len(satellites)} satellites failed propagation"],
            )

        warnings: list[str] = []
        if failed_count > 0:
            warnings.append(
                f"{failed_count}/{failed_count + len(sat_dicts)} satellites failed propagation"
            )

        czml_packets = generate_czml(sat_dicts, hours_ahead=hours_ahead_ceil)
        return CZMLResponse(czml=czml_packets, object_count=len(sat_dicts), warnings=warnings)

    @staticmethod
    def _apply_altitude_filter(
        satellites: list[Any],
        altitude_min: float | None,
        altitude_max: float | None,
    ) -> list[Any]:
        """Filter satellites by orbital altitude using OMM-derived info."""
        filtered = []
        for sat in satellites:
            try:
                info = get_orbit_info(sat.omm)
                alt = info.get("altitude_km_approx")
                if alt is None:
                    continue
                if altitude_min is not None and alt < altitude_min:
                    continue
                if altitude_max is not None and alt > altitude_max:
                    continue
                filtered.append(sat)
            except Exception:
                logger.warning(
                    "Altitude filter failed for satellite: %s", getattr(sat, "name", "?")
                )
                continue
        return filtered

    async def _propagate_satellites(
        self,
        satellites: list[Any],
        hours_ahead: int,
        step_minutes: int,
    ) -> tuple[list[dict[str, Any]], int]:
        """Propagate orbits and build satellite dicts with cartographic arrays.

        Uses batch SGP4 propagation via SatrecArray for performance.

        Returns:
            Tuple of (satellite dicts with trajectories, number of failed propagations).
        """
        if not satellites:
            return [], 0

        omm_list = [sat.omm for sat in satellites]

        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None, propagate_batch, omm_list, hours_ahead, step_minutes
        )

        n_steps = len(result.times_iso)
        time_offsets = [i * step_minutes * 60.0 for i in range(n_steps)]

        sat_dicts: list[dict[str, Any]] = []
        failed_count = 0
        for sat_idx, sat in enumerate(satellites):
            # Check if this satellite has at least one valid step
            if not result.valid_mask[sat_idx].any():
                failed_count += 1
                logger.warning(
                    "Failed to propagate orbit for %s (NORAD %d): all steps had SGP4 errors",
                    sat.name,
                    sat.norad_id,
                )
                continue

            # Build cartographic array: [time_offset_s, lon, lat, alt_m, ...]
            cartographic: list[float] = []
            for step_idx in range(n_steps):
                if result.valid_mask[sat_idx, step_idx]:
                    cartographic.extend(
                        [
                            time_offsets[step_idx],
                            float(result.lons[sat_idx, step_idx]),
                            float(result.lats[sat_idx, step_idx]),
                            float(result.alts_km[sat_idx, step_idx]) * 1000,
                        ]
                    )

            sat_dict = sat.to_dict()
            sat_dict["trajectory"] = cartographic
            if "object_type" not in sat_dict or not sat_dict["object_type"]:
                sat_dict["object_type"] = detect_object_type(sat.name)
            sat_dicts.append(sat_dict)

        total = len(satellites)
        if failed_count == total:
            logger.error(
                "All %d satellite propagations failed -- orbital data may be corrupted or stale",
                total,
            )
            raise ServiceUnavailableError(
                "All satellite propagations failed -- orbital data may be corrupted or stale"
            )
        if failed_count > 0 and failed_count > total / 2:
            logger.warning("%d/%d satellite propagations failed (>50%%)", failed_count, total)

        return sat_dicts, failed_count

    async def get_ground_track(
        self,
        norad_id: int,
        duration_minutes: int = 90,
        step_seconds: int = 60,
    ) -> GroundTrackResponse:
        """Get ground track points for a satellite."""
        satellites = await self._fetch_satellites(norad_ids=[norad_id])
        if not satellites:
            raise NotFoundError(f"Satellite with NORAD ID {norad_id} not found")

        sat = satellites[0]
        hours = duration_minutes / 60.0
        step_min = step_seconds / 60.0

        trajectory = await propagate_orbit(
            sat.omm,
            hours_ahead=int(hours) or 1,
            step_minutes=max(1, int(step_min)),
        )

        points = [
            GroundTrackPoint(
                lat=pt["lat"],
                lon=pt["lon"],
                alt_km=pt["alt_km"],
                time=pt["time"],
            )
            for pt in trajectory
        ]

        return GroundTrackResponse(
            norad_id=norad_id,
            points=points,
            duration_minutes=duration_minutes,
        )

    async def check_satellite_visibility(
        self,
        norad_id: int,
        observer_lat: float,
        observer_lon: float,
        observer_alt: float = 0,
    ) -> VisibilityResponse:
        """Check satellite visibility from an observer location."""
        satellites = await self._fetch_satellites(norad_ids=[norad_id])
        if not satellites:
            raise NotFoundError(f"Satellite with NORAD ID {norad_id} not found")

        sat = satellites[0]
        result = await check_visibility(
            sat.omm,
            observer_lat,
            observer_lon,
            observer_alt,
        )

        if "error" in result:
            raise ServiceUnavailableError(f"SGP4 propagation failed: {result['error']}")

        return VisibilityResponse(
            norad_id=norad_id,
            altitude_deg=result["altitude_deg"],
            azimuth_deg=result["azimuth_deg"],
            distance_km=result["distance_km"],
            is_visible=result["is_visible"],
        )

    async def get_orbital_info(self, norad_id: int) -> OrbitalInfoResponse:
        """Get orbital parameters for a satellite."""
        satellites = await self._fetch_satellites(norad_ids=[norad_id])
        if not satellites:
            raise NotFoundError(f"Satellite with NORAD ID {norad_id} not found")

        sat = satellites[0]
        info = get_orbit_info(sat.omm)

        if "error" in info:
            return OrbitalInfoResponse(norad_id=norad_id, error=info["error"])

        return OrbitalInfoResponse(norad_id=norad_id, **info)

    # -- CRUD saved_views -----------------------------------------------------

    async def create_view(self, user_id: uuid.UUID, data: SavedViewCreate) -> SavedView:
        """Create a saved globe view."""
        # Check for duplicate name
        result = await self._db.execute(
            select(SavedView).where(
                SavedView.user_id == user_id,
                SavedView.name == data.name,
            )
        )
        if result.scalar_one_or_none():
            raise ConflictError(f"View '{data.name}' already exists")

        view = SavedView(
            user_id=user_id,
            name=data.name,
            description=data.description,
            camera_position=data.camera_position.model_dump(),
            camera_orientation=data.camera_orientation,
            tracked_object_ids=data.tracked_object_ids,
            filters=data.filters,
        )
        self._db.add(view)
        try:
            await self._db.commit()
            await self._db.refresh(view)
        except IntegrityError:
            await self._db.rollback()
            result = await self._db.execute(
                select(SavedView).where(
                    SavedView.user_id == user_id,
                    SavedView.name == data.name,
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                raise ConflictError(f"View '{data.name}' already exists") from None
            raise
        return view

    async def list_views(
        self, user_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> list[SavedView]:
        """List all saved views for a user."""
        result = await self._db.execute(
            select(SavedView)
            .where(SavedView.user_id == user_id)
            .order_by(SavedView.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_view(self, user_id: uuid.UUID, view_id: uuid.UUID) -> SavedView:
        """Get a specific saved view."""
        result = await self._db.execute(
            select(SavedView).where(
                SavedView.id == view_id,
                SavedView.user_id == user_id,
            )
        )
        view = result.scalar_one_or_none()
        if not view:
            raise NotFoundError("View not found")
        return view

    async def update_view(
        self, user_id: uuid.UUID, view_id: uuid.UUID, data: SavedViewUpdate
    ) -> SavedView:
        """Update a saved view."""
        view = await self.get_view(user_id, view_id)

        update_data = data.model_dump(exclude_unset=True)

        # Handle is_default: clear other defaults first
        if update_data.get("is_default") is True:
            await self._db.execute(
                update(SavedView)
                .where(SavedView.user_id == user_id, SavedView.is_default.is_(True))
                .values(is_default=False)
            )

        # camera_position is already a dict after model_dump(exclude_unset=True)

        for key, value in update_data.items():
            setattr(view, key, value)

        view.updated_at = datetime.now(UTC)
        await self._db.commit()
        await self._db.refresh(view)
        return view

    async def delete_view(self, user_id: uuid.UUID, view_id: uuid.UUID) -> None:
        """Delete a saved view."""
        view = await self.get_view(user_id, view_id)
        await self._db.delete(view)
        await self._db.commit()

    # -- CRUD tracked_objects -------------------------------------------------

    async def track_object(self, user_id: uuid.UUID, data: TrackedObjectCreate) -> TrackedObject:
        """Start tracking a satellite."""
        # Check for duplicate
        result = await self._db.execute(
            select(TrackedObject).where(
                TrackedObject.user_id == user_id,
                TrackedObject.norad_id == data.norad_id,
            )
        )
        if result.scalar_one_or_none():
            raise ConflictError(f"Already tracking NORAD ID {data.norad_id}")

        obj = TrackedObject(
            user_id=user_id,
            norad_id=data.norad_id,
            custom_label=data.custom_label,
            custom_color=data.custom_color,
            notes=data.notes,
            is_favorite=data.is_favorite,
        )
        self._db.add(obj)
        try:
            await self._db.commit()
            await self._db.refresh(obj)
        except IntegrityError:
            await self._db.rollback()
            result = await self._db.execute(
                select(TrackedObject).where(
                    TrackedObject.user_id == user_id,
                    TrackedObject.norad_id == data.norad_id,
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                raise ConflictError(f"Already tracking NORAD ID {data.norad_id}") from None
            raise
        return obj

    async def list_tracked(
        self, user_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> list[TrackedObject]:
        """List all tracked objects for a user."""
        result = await self._db.execute(
            select(TrackedObject)
            .where(TrackedObject.user_id == user_id)
            .order_by(TrackedObject.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update_tracked(
        self, user_id: uuid.UUID, tracked_id: uuid.UUID, data: TrackedObjectUpdate
    ) -> TrackedObject:
        """Update a tracked object."""
        result = await self._db.execute(
            select(TrackedObject).where(
                TrackedObject.id == tracked_id,
                TrackedObject.user_id == user_id,
            )
        )
        obj = result.scalar_one_or_none()
        if not obj:
            raise NotFoundError("Tracked object not found")

        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(obj, key, value)

        await self._db.commit()
        await self._db.refresh(obj)
        return obj

    async def untrack_object(self, user_id: uuid.UUID, tracked_id: uuid.UUID) -> None:
        """Stop tracking a satellite."""
        result = await self._db.execute(
            select(TrackedObject).where(
                TrackedObject.id == tracked_id,
                TrackedObject.user_id == user_id,
            )
        )
        obj = result.scalar_one_or_none()
        if not obj:
            raise NotFoundError("Tracked object not found")
        await self._db.delete(obj)
        await self._db.commit()

    async def get_tracked_czml(
        self, user_id: uuid.UUID, propagation_minutes: int = 90
    ) -> CZMLResponse:
        """Generate CZML for all tracked objects of a user."""
        tracked = await self.list_tracked(user_id)
        if not tracked:
            return CZMLResponse(
                czml=[{"id": "document", "name": "Tracked", "version": "1.0"}],
                object_count=0,
            )
        norad_ids = [t.norad_id for t in tracked]
        return await self.generate_czml(
            norad_ids=norad_ids, propagation_minutes=propagation_minutes
        )

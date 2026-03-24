"""Globe3DService -- facade delegating to OrbitalService and UserDataService."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from backend.modules.globe_3d.orbital_service import OrbitalService
from backend.modules.globe_3d.user_data_service import UserDataService

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.globe_3d.models import SavedView, TrackedObject
    from backend.modules.globe_3d.schemas import (
        CZMLResponse,
        GroundTrackResponse,
        OrbitalInfoResponse,
        SavedViewCreate,
        SavedViewUpdate,
        TrackedObjectCreate,
        TrackedObjectUpdate,
        VisibilityResponse,
    )
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


class Globe3DService:
    """Facade -- delegates orbital ops to OrbitalService, user data to UserDataService."""

    def __init__(self, db: AsyncSession, cache: RedisCache) -> None:
        self._orbital = OrbitalService(db, cache)
        self._user_data = UserDataService(db, self._orbital)
        self._db = db
        self._cache = cache

    # -- Properties forwarding internal repos to sub-services -----------------
    # Tests patch svc._repo directly; these properties ensure the write
    # propagates to the sub-service that actually uses it.

    @property
    def _repo(self) -> Any:
        return self._orbital._repo

    @_repo.setter
    def _repo(self, value: Any) -> None:
        self._orbital._repo = value

    @property
    def _views(self) -> Any:
        return self._user_data._views

    @_views.setter
    def _views(self, value: Any) -> None:
        self._user_data._views = value

    @property
    def _tracked_repo(self) -> Any:
        return self._user_data._tracked_repo

    @_tracked_repo.setter
    def _tracked_repo(self, value: Any) -> None:
        self._user_data._tracked_repo = value

    # -- Static helpers (forwarded to OrbitalService) -------------------------

    _apply_filters = staticmethod(OrbitalService._apply_filters)
    _apply_altitude_filter = staticmethod(OrbitalService._apply_altitude_filter)

    # -- Internal methods (forwarded for backward compatibility) ----------------

    async def _fetch_satellites(
        self,
        norad_ids: list[int] | None = None,
        category: str | None = None,
    ) -> list[Any]:
        return await self._orbital._fetch_satellites(norad_ids, category)

    async def _try_serve_from_cache(
        self,
        category: str | None,
        norad_ids: list[int] | None,
        object_type: str | None,
        altitude_min: float | None,
        altitude_max: float | None,
        max_objects: int,
    ) -> CZMLResponse | None:
        return await self._orbital._try_serve_from_cache(
            category, norad_ids, object_type, altitude_min, altitude_max, max_objects
        )

    async def _propagate_satellites(
        self,
        satellites: list[Any],
        hours_ahead: int,
        step_minutes: int,
    ) -> tuple[list[dict[str, Any]], int]:
        return await self._orbital._propagate_satellites(satellites, hours_ahead, step_minutes)

    # -- CZML / Orbital (delegated to OrbitalService) -------------------------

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
        """Generate CZML data for Cesium visualization."""
        return await self._orbital.generate_czml(
            norad_ids=norad_ids,
            category=category,
            propagation_minutes=propagation_minutes,
            step_seconds=step_seconds,
            max_objects=max_objects,
            altitude_min=altitude_min,
            altitude_max=altitude_max,
            object_type=object_type,
        )

    async def get_ground_track(
        self,
        norad_id: int,
        duration_minutes: int = 90,
        step_seconds: int = 60,
    ) -> GroundTrackResponse:
        """Get ground track points for a satellite."""
        return await self._orbital.get_ground_track(norad_id, duration_minutes, step_seconds)

    async def check_satellite_visibility(
        self,
        norad_id: int,
        observer_lat: float,
        observer_lon: float,
        observer_alt: float = 0,
    ) -> VisibilityResponse:
        """Check satellite visibility from an observer location."""
        return await self._orbital.check_satellite_visibility(
            norad_id, observer_lat, observer_lon, observer_alt
        )

    async def get_orbital_info(self, norad_id: int) -> OrbitalInfoResponse:
        """Get orbital parameters for a satellite."""
        return await self._orbital.get_orbital_info(norad_id)

    # -- Saved views (delegated to UserDataService) ---------------------------

    async def create_view(self, user_id: uuid.UUID, data: SavedViewCreate) -> SavedView:
        """Create a saved globe view."""
        return await self._user_data.create_view(user_id, data)

    async def list_views(
        self, user_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> list[SavedView]:
        """List all saved views for a user."""
        return await self._user_data.list_views(user_id, limit=limit, offset=offset)

    async def get_view(self, user_id: uuid.UUID, view_id: uuid.UUID) -> SavedView:
        """Get a specific saved view."""
        return await self._user_data.get_view(user_id, view_id)

    async def update_view(
        self, user_id: uuid.UUID, view_id: uuid.UUID, data: SavedViewUpdate
    ) -> SavedView:
        """Update a saved view."""
        return await self._user_data.update_view(user_id, view_id, data)

    async def delete_view(self, user_id: uuid.UUID, view_id: uuid.UUID) -> None:
        """Delete a saved view."""
        await self._user_data.delete_view(user_id, view_id)

    # -- Tracked objects (delegated to UserDataService) -----------------------

    async def track_object(self, user_id: uuid.UUID, data: TrackedObjectCreate) -> TrackedObject:
        """Start tracking a satellite."""
        return await self._user_data.track_object(user_id, data)

    async def list_tracked(
        self, user_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> list[TrackedObject]:
        """List all tracked objects for a user."""
        return await self._user_data.list_tracked(user_id, limit=limit, offset=offset)

    async def update_tracked(
        self, user_id: uuid.UUID, tracked_id: uuid.UUID, data: TrackedObjectUpdate
    ) -> TrackedObject:
        """Update a tracked object."""
        return await self._user_data.update_tracked(user_id, tracked_id, data)

    async def untrack_object(self, user_id: uuid.UUID, tracked_id: uuid.UUID) -> None:
        """Stop tracking a satellite."""
        await self._user_data.untrack_object(user_id, tracked_id)

    async def get_tracked_czml(
        self, user_id: uuid.UUID, propagation_minutes: int = 90
    ) -> CZMLResponse:
        """Generate CZML for all tracked objects of a user."""
        return await self._user_data.get_tracked_czml(user_id, propagation_minutes)

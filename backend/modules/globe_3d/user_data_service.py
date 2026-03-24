"""UserDataService -- saved views and tracked objects CRUD."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.core.exceptions import NotFoundError
from backend.modules.globe_3d.schemas import CZMLResponse
from backend.modules.globe_3d.tracked_repository import TrackedRepository
from backend.modules.globe_3d.view_repository import ViewRepository
from backend.shared.data_sources.satellite_repository import SatelliteRepository

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.globe_3d.models import SavedView, TrackedObject
    from backend.modules.globe_3d.orbital_service import OrbitalService
    from backend.modules.globe_3d.schemas import (
        SavedViewCreate,
        SavedViewUpdate,
        TrackedObjectCreate,
        TrackedObjectUpdate,
    )

logger = logging.getLogger(__name__)


class UserDataService:
    """User-facing CRUD: saved views, tracked objects, tracked CZML."""

    def __init__(self, db: AsyncSession, orbital_service: OrbitalService) -> None:
        self._db = db
        self._orbital = orbital_service
        self._views = ViewRepository(db)
        self._tracked_repo = TrackedRepository(db)
        self._sat_repo = SatelliteRepository(db)

    # -- CRUD saved_views (delegated to ViewRepository) ------------------------

    async def create_view(self, user_id: uuid.UUID, data: SavedViewCreate) -> SavedView:
        """Create a saved globe view."""
        return await self._views.create(
            user_id,
            name=data.name,
            description=data.description,
            camera_position=data.camera_position.model_dump(),
            camera_orientation=data.camera_orientation,
            tracked_object_ids=data.tracked_object_ids,
            filters=data.filters,
        )

    async def list_views(
        self, user_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> list[SavedView]:
        """List all saved views for a user."""
        return await self._views.list(user_id, limit=limit, offset=offset)

    async def get_view(self, user_id: uuid.UUID, view_id: uuid.UUID) -> SavedView:
        """Get a specific saved view."""
        return await self._views.get(user_id, view_id)

    async def update_view(
        self, user_id: uuid.UUID, view_id: uuid.UUID, data: SavedViewUpdate
    ) -> SavedView:
        """Update a saved view."""
        return await self._views.update(user_id, view_id, data.model_dump(exclude_unset=True))

    async def delete_view(self, user_id: uuid.UUID, view_id: uuid.UUID) -> None:
        """Delete a saved view."""
        await self._views.delete(user_id, view_id)

    # -- CRUD tracked_objects (delegated to TrackedRepository) -----------------

    async def track_object(self, user_id: uuid.UUID, data: TrackedObjectCreate) -> TrackedObject:
        """Start tracking a satellite."""
        exists = await self._sat_repo.exists_by_norad_id(data.norad_id)
        if not exists:
            catalog_count = await self._sat_repo.count()
            if catalog_count > 0:
                raise NotFoundError(f"NORAD ID {data.norad_id} not found in satellite catalog")
            logger.warning("action=track_object_empty_catalog norad_id=%s", data.norad_id)
        return await self._tracked_repo.create(
            user_id,
            norad_id=data.norad_id,
            custom_label=data.custom_label,
            custom_color=data.custom_color,
            notes=data.notes,
            is_favorite=data.is_favorite,
        )

    async def list_tracked(
        self, user_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> list[TrackedObject]:
        """List all tracked objects for a user."""
        return await self._tracked_repo.list(user_id, limit=limit, offset=offset)

    async def update_tracked(
        self, user_id: uuid.UUID, tracked_id: uuid.UUID, data: TrackedObjectUpdate
    ) -> TrackedObject:
        """Update a tracked object."""
        return await self._tracked_repo.update(
            user_id, tracked_id, data.model_dump(exclude_unset=True)
        )

    async def untrack_object(self, user_id: uuid.UUID, tracked_id: uuid.UUID) -> None:
        """Stop tracking a satellite."""
        await self._tracked_repo.delete(user_id, tracked_id)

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
        return await self._orbital.generate_czml(
            norad_ids=norad_ids, propagation_minutes=propagation_minutes
        )

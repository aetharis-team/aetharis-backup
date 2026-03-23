"""Repository for SavedView CRUD operations."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, NotFoundError
from backend.modules.globe_3d.models import SavedView

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class ViewRepository:
    """Async CRUD repository for saved globe views."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str | None = None,
        camera_position: dict[str, Any],
        camera_orientation: dict[str, Any] | None = None,
        tracked_object_ids: list[int] | None = None,
        filters: dict[str, Any] | None = None,
    ) -> SavedView:
        """Create a saved globe view."""
        result = await self._db.execute(
            select(SavedView).where(
                SavedView.user_id == user_id,
                SavedView.name == name,
            )
        )
        if result.scalar_one_or_none():
            raise ConflictError(f"View '{name}' already exists")

        view = SavedView(
            user_id=user_id,
            name=name,
            description=description,
            camera_position=camera_position,
            camera_orientation=camera_orientation,
            tracked_object_ids=tracked_object_ids,
            filters=filters,
        )
        self._db.add(view)
        try:
            await self._db.commit()
            await self._db.refresh(view)
        except IntegrityError:
            logger.debug(
                "IntegrityError on create_view (race condition), user_id=%s name=%s", user_id, name
            )
            await self._db.rollback()
            result = await self._db.execute(
                select(SavedView).where(
                    SavedView.user_id == user_id,
                    SavedView.name == name,
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                raise ConflictError(f"View '{name}' already exists") from None
            raise
        return view

    async def list(self, user_id: uuid.UUID, limit: int = 100, offset: int = 0) -> list[SavedView]:
        """List all saved views for a user."""
        result = await self._db.execute(
            select(SavedView)
            .where(SavedView.user_id == user_id)
            .order_by(SavedView.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get(self, user_id: uuid.UUID, view_id: uuid.UUID) -> SavedView:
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

    async def update(
        self, user_id: uuid.UUID, view_id: uuid.UUID, update_data: dict[str, Any]
    ) -> SavedView:
        """Update a saved view."""
        view = await self.get(user_id, view_id)

        if update_data.get("is_default") is True:
            await self._db.execute(
                update(SavedView)
                .where(SavedView.user_id == user_id, SavedView.is_default.is_(True))
                .values(is_default=False)
            )

        for key, value in update_data.items():
            setattr(view, key, value)

        view.updated_at = datetime.now(UTC)
        await self._db.commit()
        await self._db.refresh(view)
        return view

    async def delete(self, user_id: uuid.UUID, view_id: uuid.UUID) -> None:
        """Delete a saved view."""
        view = await self.get(user_id, view_id)
        await self._db.delete(view)
        await self._db.commit()

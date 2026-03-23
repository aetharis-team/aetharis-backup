"""Repository for TrackedObject CRUD operations."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, NotFoundError
from backend.modules.globe_3d.models import TrackedObject

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class TrackedRepository:
    """Async CRUD repository for tracked satellite objects."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        user_id: uuid.UUID,
        *,
        norad_id: int,
        custom_label: str | None = None,
        custom_color: str | None = None,
        notes: str | None = None,
        is_favorite: bool = False,
    ) -> TrackedObject:
        """Start tracking a satellite."""
        result = await self._db.execute(
            select(TrackedObject).where(
                TrackedObject.user_id == user_id,
                TrackedObject.norad_id == norad_id,
            )
        )
        if result.scalar_one_or_none():
            raise ConflictError(f"Already tracking NORAD ID {norad_id}")

        obj = TrackedObject(
            user_id=user_id,
            norad_id=norad_id,
            custom_label=custom_label,
            custom_color=custom_color,
            notes=notes,
            is_favorite=is_favorite,
        )
        self._db.add(obj)
        try:
            await self._db.commit()
            await self._db.refresh(obj)
        except IntegrityError:
            logger.debug(
                "IntegrityError on track_object (race condition), user_id=%s norad_id=%s",
                user_id,
                norad_id,
            )
            await self._db.rollback()
            result = await self._db.execute(
                select(TrackedObject).where(
                    TrackedObject.user_id == user_id,
                    TrackedObject.norad_id == norad_id,
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                raise ConflictError(f"Already tracking NORAD ID {norad_id}") from None
            raise
        return obj

    async def list(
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

    async def update(
        self, user_id: uuid.UUID, tracked_id: uuid.UUID, update_data: dict[str, Any]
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

        for key, value in update_data.items():
            setattr(obj, key, value)

        await self._db.commit()
        await self._db.refresh(obj)
        return obj

    async def delete(self, user_id: uuid.UUID, tracked_id: uuid.UUID) -> None:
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

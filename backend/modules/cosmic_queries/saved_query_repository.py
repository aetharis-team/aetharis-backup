"""Repository for SavedQuery CRUD operations."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from backend.core.exceptions import NotFoundError
from backend.modules.cosmic_queries.models import SavedQuery

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class SavedQueryRepository:
    """Async CRUD repository for saved queries."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list(
        self, user_id: uuid.UUID, *, limit: int = 100, offset: int = 0
    ) -> list[SavedQuery]:
        """List saved queries for a user, ordered by creation date."""
        result = await self._db.execute(
            select(SavedQuery)
            .where(SavedQuery.user_id == user_id)
            .order_by(SavedQuery.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        description: str | None,
        query_params: dict[str, Any],
    ) -> SavedQuery:
        """Create a new saved query."""
        sq = SavedQuery(
            user_id=user_id,
            name=name,
            description=description,
            query_params=query_params,
        )
        self._db.add(sq)
        await self._db.commit()
        await self._db.refresh(sq)
        return sq

    async def delete(self, query_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Delete a saved query."""
        result = await self._db.execute(
            select(SavedQuery).where(
                SavedQuery.id == query_id,
                SavedQuery.user_id == user_id,
            )
        )
        sq = result.scalar_one_or_none()
        if not sq:
            raise NotFoundError("Saved query not found")
        await self._db.delete(sq)
        await self._db.commit()

"""Repository for QueryHistory CRUD operations."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select

from backend.core.exceptions import NotFoundError
from backend.modules.cosmic_queries.models import QueryHistory

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class HistoryRepository:
    """Async CRUD repository for query history entries."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_active_count(self, user_id: uuid.UUID) -> int:
        """Count active (non-archived) history entries for a user.

        Uses a subquery with FOR UPDATE to lock matching rows and prevent
        concurrent over-insertion, while counting server-side via COUNT(*).
        """
        locked_ids = (
            select(QueryHistory.id)
            .where(
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
            .with_for_update()
            .subquery()
        )
        result = await self._db.execute(select(func.count()).select_from(locked_ids))
        return result.scalar_one()

    async def get_oldest_non_favorite(self, user_id: uuid.UUID) -> QueryHistory | None:
        """Return the oldest active non-favorite entry, or None."""
        result = await self._db.execute(
            select(QueryHistory)
            .where(
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
                QueryHistory.is_favorite == False,  # noqa: E712
            )
            .order_by(QueryHistory.created_at.asc())
            .limit(1)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        catalog_type: str,
        catalog_name: str,
        query_params: dict[str, Any],
        result_count: int,
        display_label: str,
        result_summary: dict[str, Any] | None = None,
    ) -> QueryHistory:
        """Create a new history entry."""
        entry = QueryHistory(
            user_id=user_id,
            catalog_type=catalog_type,
            catalog_name=catalog_name,
            query_params=query_params,
            result_count=result_count,
            display_label=display_label,
            result_summary=result_summary,
        )
        self._db.add(entry)
        await self._db.commit()
        await self._db.refresh(entry)
        return entry

    async def archive_by_id(self, entry_id: uuid.UUID) -> None:
        """Archive a history entry by ID (internal FIFO use, no user guard)."""
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.is_archived = True
        await self._db.commit()

    async def archive(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Archive (soft-delete) a history entry."""
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.is_archived = True
        await self._db.commit()

    async def list(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 100,
        offset: int = 0,
        search: str | None = None,
    ) -> list[QueryHistory]:
        """List active history entries for a user."""
        stmt = (
            select(QueryHistory)
            .where(
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
            .order_by(QueryHistory.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(QueryHistory.display_label.ilike(f"%{escaped}%"))
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def toggle_favorite(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """Toggle favorite status. Returns the new is_favorite value."""
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.is_favorite = not entry.is_favorite
        await self._db.commit()
        return entry.is_favorite

    async def rename(self, entry_id: uuid.UUID, user_id: uuid.UUID, label: str) -> QueryHistory:
        """Rename a history entry's display label."""
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.display_label = label
        await self._db.commit()
        await self._db.refresh(entry)
        return entry

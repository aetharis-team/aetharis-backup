"""CatalogHistoryService -- query history and saved queries."""

from __future__ import annotations

import uuid  # noqa: TC003
from typing import TYPE_CHECKING, Any

from backend.core.config import get_settings
from backend.core.exceptions import ConflictError
from backend.modules.cosmic_queries.history_repository import HistoryRepository
from backend.modules.cosmic_queries.label_builder import (
    build_crossmatch_meta,
    build_multi_meta,
    build_single_meta,
)
from backend.modules.cosmic_queries.saved_query_repository import SavedQueryRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery


class CatalogHistoryService:
    """Sub-service for query history and saved queries."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._history_repo = HistoryRepository(db)
        self._saved_repo = SavedQueryRepository(db)

    # -- History (typed save methods) ------------------------------------------

    async def _ensure_history_capacity(self, user_id: uuid.UUID) -> None:
        """Ensure there is room for a new history entry (FIFO archival)."""
        settings = get_settings()
        max_active = settings.history_max_active_entries

        count = await self._history_repo.get_active_count(user_id)
        if count >= max_active:
            oldest = await self._history_repo.get_oldest_non_favorite(user_id)
            if oldest is None:
                raise ConflictError(
                    "All active history entries are favorites. "
                    "Remove a favorite before adding new queries."
                )
            await self._history_repo.archive_by_id(oldest.id)

    async def save_single_query_history(
        self,
        *,
        user_id: uuid.UUID,
        catalog_name: str,
        ra: float,
        dec: float,
        query_params: dict[str, Any],
        result_count: int,
    ) -> QueryHistory:
        """Save history for a single-catalog query."""
        meta = build_single_meta(catalog_name, ra, dec, result_count)

        await self._ensure_history_capacity(user_id)
        return await self._history_repo.create(
            user_id=user_id,
            catalog_type="single",
            catalog_name=catalog_name,
            query_params=query_params,
            result_count=result_count,
            display_label=meta.display_label,
            result_summary=meta.result_summary,
        )

    async def save_multi_query_history(
        self,
        *,
        user_id: uuid.UUID,
        catalogs: list[str],
        ra: float,
        dec: float,
        query_params: dict[str, Any],
        result_count: int,
    ) -> QueryHistory:
        """Save history for a multi-catalog query."""
        meta = build_multi_meta(catalogs, ra, dec, result_count)

        await self._ensure_history_capacity(user_id)
        return await self._history_repo.create(
            user_id=user_id,
            catalog_type="multi",
            catalog_name=",".join(catalogs),
            query_params=query_params,
            result_count=result_count,
            display_label=meta.display_label,
            result_summary=meta.result_summary,
        )

    async def save_crossmatch_history(
        self,
        *,
        user_id: uuid.UUID,
        ra: float,
        dec: float,
        query_params: dict[str, Any],
        result_count: int,
        max_sep_arcsec: float,
    ) -> QueryHistory:
        """Save history for a crossmatch query."""
        meta = build_crossmatch_meta(ra, dec, result_count, max_sep_arcsec)

        await self._ensure_history_capacity(user_id)
        return await self._history_repo.create(
            user_id=user_id,
            catalog_type="crossmatch",
            catalog_name="gaia+crossmatch",
            query_params=query_params,
            result_count=result_count,
            display_label=meta.display_label,
            result_summary=meta.result_summary,
        )

    # -- History passthrough ---------------------------------------------------

    async def list_history(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 100,
        offset: int = 0,
        search: str | None = None,
    ) -> list[QueryHistory]:
        return await self._history_repo.list(user_id, limit=limit, offset=offset, search=search)

    async def toggle_favorite(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        return await self._history_repo.toggle_favorite(entry_id, user_id)

    async def archive_history(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self._history_repo.archive(entry_id, user_id)

    async def rename_history(
        self, entry_id: uuid.UUID, user_id: uuid.UUID, label: str
    ) -> QueryHistory:
        return await self._history_repo.rename(entry_id, user_id, label)

    # -- Saved queries passthrough ---------------------------------------------

    async def list_saved_queries(
        self, user_id: uuid.UUID, *, limit: int = 100, offset: int = 0
    ) -> list[SavedQuery]:
        return await self._saved_repo.list(user_id, limit=limit, offset=offset)

    async def create_saved_query(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str | None,
        query_params: dict[str, Any],
    ) -> SavedQuery:
        return await self._saved_repo.create(
            user_id=user_id,
            name=name,
            description=description,
            query_params=query_params,
        )

    async def delete_saved_query(self, query_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self._saved_repo.delete(query_id, user_id)

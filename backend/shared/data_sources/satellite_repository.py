"""Repository for satellite catalog read/write operations."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import Text, func, or_, select, text
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import insert as pg_insert

from backend.shared.data_sources.models import SatelliteCatalog

if TYPE_CHECKING:
    from sqlalchemy.engine import CursorResult
    from sqlalchemy.ext.asyncio import AsyncSession

_UPSERT_CHUNK_SIZE = 1000


class SatelliteRepository:
    """Data-access layer for the local satellite catalog."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def upsert_batch(self, satellites: list[SatelliteCatalog]) -> int:
        """Batch upsert by norad_id. Returns count of upserted rows."""
        if not satellites:
            return 0

        total = 0
        for chunk_start in range(0, len(satellites), _UPSERT_CHUNK_SIZE):
            chunk = satellites[chunk_start : chunk_start + _UPSERT_CHUNK_SIZE]
            values = [
                {
                    "id": sat.id if sat.id is not None else uuid.uuid4(),
                    "norad_id": sat.norad_id,
                    "object_name": sat.object_name,
                    "object_id": sat.object_id,
                    "epoch": sat.epoch,
                    "omm_fields": sat.omm_fields,
                    "source": sat.source,
                    "categories": sat.categories,
                    "object_type": sat.object_type,
                    "created_at": sat.created_at
                    if sat.created_at is not None
                    else datetime.now(UTC),
                    "updated_at": sat.updated_at,
                }
                for sat in chunk
            ]
            stmt = pg_insert(SatelliteCatalog).values(values)
            stmt = stmt.on_conflict_do_update(
                index_elements=["norad_id"],
                set_={
                    "object_name": stmt.excluded.object_name,
                    "object_id": stmt.excluded.object_id,
                    "epoch": stmt.excluded.epoch,
                    "omm_fields": stmt.excluded.omm_fields,
                    "source": stmt.excluded.source,
                    "categories": text(
                        "ARRAY(SELECT DISTINCT unnest("
                        "shared_satellite_catalog.categories || excluded.categories))"
                    ),
                    "object_type": stmt.excluded.object_type,
                    "updated_at": datetime.now(UTC),
                },
                where=or_(
                    SatelliteCatalog.epoch.is_(None),
                    stmt.excluded.epoch > SatelliteCatalog.epoch,
                ),
            )
            result = cast("CursorResult[Any]", await self._db.execute(stmt))
            total += result.rowcount

        return total

    async def get_by_category(
        self, category: str, *, limit: int = 100, offset: int = 0
    ) -> list[SatelliteCatalog]:
        """Get satellites that have `category` in their categories array."""
        stmt = (
            select(SatelliteCatalog)
            .where(SatelliteCatalog.categories.op("@>")(sql_cast([category], ARRAY(Text))))
            .offset(offset)
            .limit(limit)
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_norad_ids(self, norad_ids: list[int]) -> list[SatelliteCatalog]:
        """Get satellites by NORAD IDs."""
        if not norad_ids:
            return []
        stmt = select(SatelliteCatalog).where(SatelliteCatalog.norad_id.in_(norad_ids))
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_type(
        self, object_type: str, *, limit: int = 100, offset: int = 0
    ) -> list[SatelliteCatalog]:
        """Get satellites by object type."""
        stmt = (
            select(SatelliteCatalog)
            .where(SatelliteCatalog.object_type == object_type)
            .offset(offset)
            .limit(limit)
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def exists_by_norad_id(self, norad_id: int) -> bool:
        """Check whether a satellite with the given NORAD ID exists in the catalog."""
        stmt = select(
            select(SatelliteCatalog).where(SatelliteCatalog.norad_id == norad_id).exists()
        )
        result = await self._db.execute(stmt)
        return bool(result.scalar())

    async def count(self) -> int:
        """Total count of satellites in catalog."""
        stmt = select(func.count()).select_from(SatelliteCatalog)
        result = await self._db.execute(stmt)
        return result.scalar() or 0

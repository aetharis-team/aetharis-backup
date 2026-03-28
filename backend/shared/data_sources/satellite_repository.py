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

    async def purge_category(self, category: str, active_norad_ids: list[int]) -> int:
        """Remove *category* from satellites not in *active_norad_ids*.

        Uses ``array_remove`` so a satellite that no longer appears in a
        CelesTrak category loses that tag, while satellites still present
        (or tagged from another source like SpaceTrack) are untouched.

        Returns the number of rows actually modified.
        """
        if not active_norad_ids:
            stmt = text(
                "UPDATE shared_satellite_catalog "
                "SET categories = array_remove(categories, :category), "
                "    updated_at = now() "
                "WHERE :category = ANY(categories)"
            )
            result = cast(
                "CursorResult[Any]",
                await self._db.execute(stmt, {"category": category}),
            )
        else:
            stmt = text(
                "UPDATE shared_satellite_catalog "
                "SET categories = array_remove(categories, :category), "
                "    updated_at = now() "
                "WHERE :category = ANY(categories) "
                "AND norad_id != ALL(:active_ids)"
            )
            result = cast(
                "CursorResult[Any]",
                await self._db.execute(
                    stmt,
                    {"category": category, "active_ids": active_norad_ids},
                ),
            )
        return result.rowcount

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

    async def count_by_category(self, category: str) -> int:
        """Count satellites that have *category* in their categories array."""
        stmt = (
            select(func.count())
            .select_from(SatelliteCatalog)
            .where(SatelliteCatalog.categories.op("@>")(sql_cast([category], ARRAY(Text))))
        )
        result = await self._db.execute(stmt)
        return result.scalar() or 0

    async def search_by_name(self, name: str) -> SatelliteCatalog | None:
        """Search satellite by name or NORAD ID.

        Resolution order:
        1. If *name* is a pure integer, look up by norad_id (exact).
        2. Exact match on object_name (case-insensitive).
        3. ILIKE substring match, preferring PAYLOAD type and most recent epoch.

        Returns the best single match, or ``None`` if nothing matches.
        """
        # -- 1. NORAD ID lookup (numeric input) --
        stripped = name.strip()
        if stripped.isdigit():
            norad_id = int(stripped)
            stmt = select(SatelliteCatalog).where(SatelliteCatalog.norad_id == norad_id)
            result = await self._db.execute(stmt)
            sat = result.scalars().first()
            if sat is not None:
                return sat

        # -- 2. Exact match (case-insensitive) --
        stmt = select(SatelliteCatalog).where(
            func.upper(SatelliteCatalog.object_name) == func.upper(stripped)
        )
        result = await self._db.execute(stmt)
        sat = result.scalars().first()
        if sat is not None:
            return sat

        # -- 3. ILIKE substring, prefer PAYLOAD, most recent epoch --
        escaped = stripped.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = (
            select(SatelliteCatalog)
            .where(SatelliteCatalog.object_name.ilike(f"%{escaped}%"))
            .order_by(
                # PAYLOAD first (true sorts after false, so we negate)
                (SatelliteCatalog.object_type == "PAYLOAD").desc(),
                SatelliteCatalog.epoch.desc().nulls_last(),
            )
            .limit(1)
        )
        result = await self._db.execute(stmt)
        return result.scalars().first()

"""POI persistence repository for the Discovery Engine.

Async SQLAlchemy CRUD for POIs (core model only).
External POI and match operations live in external_poi_repository.py.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from backend.modules.discovery_engine.models import POI

if TYPE_CHECKING:
    import uuid as uuid_mod

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


_ALLOWED_ORDER_COLUMNS: frozenset[str] = frozenset({"score", "created_at", "source_id"})


class POIRepository:
    """Async CRUD repository for POIs (core model only)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_poi(
        self,
        *,
        user_id: uuid_mod.UUID,
        source_id: str,
        rule_id: uuid_mod.UUID,
        rule_name: str,
        score: float = 0.0,
        ra: float,
        dec: float,
        source_data: dict[str, Any],
        anomalies: list[dict[str, Any]] | None = None,
        region: str | None = None,
    ) -> POI:
        """Create a single POI."""
        poi = POI(
            user_id=user_id,
            source_id=source_id,
            rule_id=rule_id,
            rule_name=rule_name,
            score=score,
            ra=ra,
            dec=dec,
            source_data=source_data,
            anomalies=anomalies or [],
            region=region,
        )
        self._session.add(poi)
        await self._session.commit()
        await self._session.refresh(poi)
        return poi

    async def create_pois_batch(
        self,
        pois_data: list[dict[str, Any]],
        *,
        user_id: uuid_mod.UUID,
    ) -> int:
        """Batch create POIs, skipping duplicates. Returns count created."""
        created = 0
        for data in pois_data:
            async with self._session.begin_nested():
                poi = POI(
                    user_id=user_id,
                    source_id=data["source_id"],
                    rule_id=data["rule_id"],
                    rule_name=data["rule_name"],
                    score=data.get("score", 0.0),
                    ra=data["ra"],
                    dec=data["dec"],
                    source_data=data.get("source_data", {}),
                    anomalies=data.get("anomalies", []),
                    region=data.get("region"),
                )
                self._session.add(poi)
                try:
                    await self._session.flush()
                    created += 1
                except SQLAlchemyError as exc:
                    logger.warning(
                        "create_pois_batch: skipping POI source_id=%s (%s: %s)",
                        data.get("source_id"),
                        type(exc).__name__,
                        exc,
                        exc_info=True,
                    )
        if created > 0:
            await self._session.commit()
        return created

    async def filter_existing_source_ids(
        self, source_ids: list[str], user_id: uuid_mod.UUID
    ) -> set[str]:
        """Return source_ids that already exist for this user (any rule)."""
        if not source_ids:
            return set()
        result = await self._session.execute(
            select(POI.source_id).where(
                POI.source_id.in_(source_ids),
                POI.user_id == user_id,
            )
        )
        return set(result.scalars().all())

    async def bulk_create_pois(self, pois: list[POI]) -> list[POI]:
        """Bulk create POIs in a single flush+commit. Returns POIs with assigned IDs."""
        if not pois:
            return []
        self._session.add_all(pois)
        await self._session.flush()
        await self._session.commit()
        return pois

    async def get_poi(self, poi_id: uuid_mod.UUID) -> POI | None:
        """Get a POI by ID."""
        result = await self._session.execute(select(POI).where(POI.id == poi_id))
        return result.scalar_one_or_none()

    async def list_pois(
        self,
        *,
        user_id: uuid_mod.UUID,
        status: str | None = None,
        min_score: float | None = None,
        order_by: str = "score",
        descending: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> list[POI]:
        """List POIs with filtering and pagination."""
        query = select(POI).where(POI.user_id == user_id)

        if status:
            query = query.where(POI.status == status)
        if min_score is not None:
            query = query.where(POI.score >= min_score)

        if order_by not in _ALLOWED_ORDER_COLUMNS:
            raise ValueError(f"Invalid order_by column: {order_by}")
        order_col = getattr(POI, order_by)
        query = query.order_by(order_col.desc()) if descending else query.order_by(order_col.asc())

        query = query.limit(limit).offset(offset)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def count_pois(
        self,
        *,
        user_id: uuid_mod.UUID,
        status: str | None = None,
        min_score: float | None = None,
    ) -> int:
        """Count POIs matching filters (for pagination total)."""
        query = select(func.count()).select_from(POI).where(POI.user_id == user_id)
        if status:
            query = query.where(POI.status == status)
        if min_score is not None:
            query = query.where(POI.score >= min_score)
        result = await self._session.execute(query)
        return result.scalar_one()

    async def update_poi_status(
        self, poi_id: uuid_mod.UUID, status: str, notes: str | None = None
    ) -> bool:
        """Update a POI's status and optional notes. Returns True if found."""
        poi = await self.get_poi(poi_id)
        if not poi:
            return False
        poi.status = status
        if notes is not None:
            poi.notes = notes
        poi.updated_at = datetime.now(UTC)
        await self._session.commit()
        return True

    async def update_poi_interpretation(self, poi_id: uuid_mod.UUID, interpretation: str) -> bool:
        """Update a POI's LLM interpretation. Returns True if found."""
        poi = await self.get_poi(poi_id)
        if not poi:
            return False
        poi.interpretation = interpretation
        poi.updated_at = datetime.now(UTC)
        await self._session.commit()
        return True

    async def delete_poi(self, poi_id: uuid_mod.UUID) -> bool:
        """Delete a POI. Returns True if found."""
        poi = await self.get_poi(poi_id)
        if not poi:
            return False
        await self._session.delete(poi)
        await self._session.commit()
        return True

    async def get_poi_stats(self, user_id: uuid_mod.UUID) -> dict[str, Any]:
        """Get POI statistics for a user."""
        # Query 1: scalar aggregations
        agg_result = await self._session.execute(
            select(
                func.count(),
                func.avg(POI.score),
                func.count().filter(POI.score > 70),
            )
            .select_from(POI)
            .where(POI.user_id == user_id)
        )
        row = agg_result.one()
        total = row[0] or 0
        avg_score = row[1] or 0.0
        high_priority = row[2] or 0

        # Query 2: breakdown by status
        status_result = await self._session.execute(
            select(POI.status, func.count()).where(POI.user_id == user_id).group_by(POI.status)
        )
        by_status: dict[str, int] = {r[0]: r[1] for r in status_result.all()}

        return {
            "total": total,
            "by_status": by_status,
            "avg_score": round(float(avg_score), 1),
            "high_priority": high_priority,
        }

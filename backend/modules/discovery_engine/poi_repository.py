"""POI persistence repository for the Discovery Engine.

Async SQLAlchemy CRUD for POIs, external POIs, and matches.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from backend.modules.discovery_engine.models import (
    POI,
    ExternalPOI,
    POIExternalMatch,
)
from backend.modules.discovery_engine.schemas import (
    ExternalMatchResponse,
    POIListResponse,
    POIResponse,
)

if TYPE_CHECKING:
    import uuid as uuid_mod

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# -- Pure helpers (no I/O) ---------------------------------------------------


def poi_to_response(poi: Any) -> POIResponse:
    """Convert a POI ORM object to a response schema."""
    ext_matches = []
    if hasattr(poi, "external_matches") and poi.external_matches:
        for m in poi.external_matches:
            ep = m.external_poi
            ext_matches.append(
                ExternalMatchResponse(
                    external_id=ep.external_id,
                    source=ep.source,
                    name=ep.name,
                    object_type=ep.object_type,
                    separation_arcsec=m.separation_arcsec,
                    confidence=m.confidence,
                )
            )
    return POIResponse(
        id=poi.id,
        source_id=poi.source_id,
        rule_id=poi.rule_id,
        rule_name=poi.rule_name,
        status=poi.status,
        score=poi.score,
        ra=poi.ra,
        dec=poi.dec,
        source_data=poi.source_data,
        anomalies=poi.anomalies,
        interpretation=poi.interpretation,
        notes=poi.notes,
        region=poi.region,
        created_at=poi.created_at,
        updated_at=poi.updated_at,
        external_matches=ext_matches,
    )


class POIRepository:
    """Async CRUD repository for POIs, external POIs, and matches."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # -- Response-ready methods ----------------------------------------------

    async def get_poi_response(
        self, poi_id: uuid_mod.UUID, *, user_id: uuid_mod.UUID
    ) -> POIResponse:
        """Get a POI by ID as a response schema, with ownership check."""
        from backend.core.exceptions import NotFoundError

        poi = await self.get_poi(poi_id)
        if not poi or poi.user_id != user_id:
            raise NotFoundError("POI not found")
        return poi_to_response(poi)

    async def list_pois_response(
        self,
        *,
        user_id: uuid_mod.UUID,
        status: str | None = None,
        min_score: float | None = None,
        order_by: str = "score",
        descending: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> POIListResponse:
        """List POIs as a paginated response schema."""
        pois = await self.list_pois(
            user_id=user_id,
            status=status,
            min_score=min_score,
            order_by=order_by,
            descending=descending,
            limit=limit,
            offset=offset,
        )
        total = await self.count_pois(user_id=user_id, status=status, min_score=min_score)
        return POIListResponse(
            total=total,
            pois=[poi_to_response(p) for p in pois],
        )

    # -- POI CRUD ------------------------------------------------------------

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

        order_col = getattr(POI, order_by, POI.score)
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
        # Total
        total_result = await self._session.execute(
            select(func.count()).select_from(POI).where(POI.user_id == user_id)
        )
        total = total_result.scalar() or 0

        # By status
        status_result = await self._session.execute(
            select(POI.status, func.count()).where(POI.user_id == user_id).group_by(POI.status)
        )
        by_status: dict[str, int] = {row[0]: row[1] for row in status_result.all()}

        # Avg score
        avg_result = await self._session.execute(
            select(func.avg(POI.score)).where(POI.user_id == user_id)
        )
        avg_score = avg_result.scalar() or 0.0

        # High-priority count (score > 70)
        high_prio_result = await self._session.execute(
            select(func.count()).select_from(POI).where(POI.user_id == user_id, POI.score > 70)
        )
        high_priority = high_prio_result.scalar() or 0

        return {
            "total": total,
            "by_status": by_status,
            "avg_score": round(float(avg_score), 1),
            "high_priority": high_priority,
        }

    # -- External POI --------------------------------------------------------

    async def get_or_create_external_poi(
        self,
        *,
        user_id: uuid_mod.UUID,
        external_id: str,
        source: str,
        ra: float,
        dec: float,
        name: str,
        object_type: str | None = None,
        magnitude: float | None = None,
        aliases: list[str] | None = None,
        properties: dict[str, Any] | None = None,
        variability_type: str | None = None,
        discovery_date: str | None = None,
    ) -> tuple[ExternalPOI, bool]:
        """Get an existing ExternalPOI by (source, external_id, user_id) or create it.

        Returns (external_poi, created) where created is True if a new row was inserted.
        """
        result = await self._session.execute(
            select(ExternalPOI).where(
                ExternalPOI.source == source,
                ExternalPOI.external_id == external_id,
                ExternalPOI.user_id == user_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            return existing, False

        new_poi = await self.create_external_poi(
            user_id=user_id,
            external_id=external_id,
            source=source,
            ra=ra,
            dec=dec,
            name=name,
            object_type=object_type,
            magnitude=magnitude,
            aliases=aliases,
            properties=properties,
            variability_type=variability_type,
            discovery_date=discovery_date,
        )
        return new_poi, True

    async def create_external_poi(
        self,
        *,
        user_id: uuid_mod.UUID,
        external_id: str,
        source: str,
        ra: float,
        dec: float,
        name: str,
        object_type: str | None = None,
        magnitude: float | None = None,
        aliases: list[str] | None = None,
        properties: dict[str, Any] | None = None,
        variability_type: str | None = None,
        discovery_date: str | None = None,
    ) -> ExternalPOI:
        """Create an external POI."""
        epoi = ExternalPOI(
            user_id=user_id,
            external_id=external_id,
            source=source,
            ra=ra,
            dec=dec,
            name=name,
            object_type=object_type,
            magnitude=magnitude,
            aliases=aliases or [],
            properties=properties or {},
            variability_type=variability_type,
            discovery_date=discovery_date,
        )
        self._session.add(epoi)
        await self._session.commit()
        await self._session.refresh(epoi)
        return epoi

    async def create_external_pois_batch(
        self,
        pois_data: list[dict[str, Any]],
        *,
        user_id: uuid_mod.UUID,
    ) -> int:
        """Batch create external POIs, skipping duplicates."""
        created = 0
        for data in pois_data:
            async with self._session.begin_nested():
                epoi = ExternalPOI(
                    user_id=user_id,
                    external_id=data["external_id"],
                    source=data["source"],
                    ra=data["ra"],
                    dec=data["dec"],
                    name=data["name"],
                    object_type=data.get("object_type"),
                    magnitude=data.get("magnitude"),
                    aliases=data.get("aliases", []),
                    properties=data.get("properties", {}),
                    variability_type=data.get("variability_type"),
                    discovery_date=data.get("discovery_date"),
                )
                self._session.add(epoi)
                try:
                    await self._session.flush()
                    created += 1
                except SQLAlchemyError as exc:
                    logger.warning(
                        "create_external_pois_batch: skipping external_id=%s (%s: %s)",
                        data.get("external_id"),
                        type(exc).__name__,
                        exc,
                        exc_info=True,
                    )
        if created > 0:
            await self._session.commit()
        return created

    async def find_nearby_external(
        self,
        *,
        user_id: uuid_mod.UUID,
        ra: float,
        dec: float,
        radius_deg: float = 0.05,
        source: str | None = None,
    ) -> list[ExternalPOI]:
        """Find external POIs near given coordinates using bounding box.

        Handles RA wrap-around at the 0/360 degree boundary.
        """
        from sqlalchemy import or_

        ra_min = ra - radius_deg
        ra_max = ra + radius_deg

        conditions = [ExternalPOI.user_id == user_id]

        # RA wrap-around handling
        if ra_min < 0:
            conditions.append(
                or_(
                    ExternalPOI.ra >= (ra_min % 360),
                    ExternalPOI.ra <= ra_max,
                )
            )
        elif ra_max > 360:
            conditions.append(
                or_(
                    ExternalPOI.ra >= ra_min,
                    ExternalPOI.ra <= (ra_max % 360),
                )
            )
        else:
            conditions.append(ExternalPOI.ra.between(ra_min, ra_max))

        conditions.append(ExternalPOI.dec.between(dec - radius_deg, dec + radius_deg))

        query = select(ExternalPOI).where(*conditions)
        if source:
            query = query.where(ExternalPOI.source == source)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def link_match(
        self,
        *,
        poi_id: uuid_mod.UUID,
        external_poi_id: uuid_mod.UUID,
        separation_arcsec: float,
        confidence: float,
    ) -> POIExternalMatch:
        """Link a POI to an external POI match."""
        match = POIExternalMatch(
            poi_id=poi_id,
            external_poi_id=external_poi_id,
            separation_arcsec=separation_arcsec,
            confidence=confidence,
        )
        self._session.add(match)
        await self._session.commit()
        await self._session.refresh(match)
        return match

    async def get_matches_for_poi(self, poi_id: uuid_mod.UUID) -> list[POIExternalMatch]:
        """Get all external matches for a POI."""
        result = await self._session.execute(
            select(POIExternalMatch).where(POIExternalMatch.poi_id == poi_id)
        )
        return list(result.scalars().all())

"""POI persistence service for the Discovery Engine.

Async SQLAlchemy CRUD for POIs, discovery rules, external POIs, and matches.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from backend.modules.discovery_engine.models import (
    POI,
    DiscoveryRule,
    ExternalPOI,
    POIExternalMatch,
)

if TYPE_CHECKING:
    import uuid as uuid_mod

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class POIService:
    """Async CRUD service for POIs and discovery rules."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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

    async def get_rule_stats(self, user_id: uuid_mod.UUID) -> dict[str, int]:
        """Aggregate rule counts (total, enabled, preset, custom) for a user."""
        rules = await self.list_rules(user_id=user_id)
        preset_count = sum(1 for r in rules if r.is_preset)
        custom_count = sum(1 for r in rules if not r.is_preset)
        enabled_count = sum(1 for r in rules if r.enabled)
        return {
            "total": preset_count + custom_count,
            "enabled": enabled_count,
            "preset_count": preset_count,
            "custom_count": custom_count,
        }

    # -- Rules DB CRUD -------------------------------------------------------

    async def save_rule(
        self,
        *,
        user_id: uuid_mod.UUID | None = None,
        name: str,
        description: str | None = None,
        conditions: list[dict[str, Any]],
        priority: str = "medium",
        tags: list[str] | None = None,
        is_preset: bool = False,
    ) -> DiscoveryRule:
        """Save a discovery rule to the database."""
        rule = DiscoveryRule(
            user_id=user_id,
            name=name,
            description=description,
            conditions=conditions,
            priority=priority,
            tags=tags or [],
            is_preset=is_preset,
        )
        self._session.add(rule)
        await self._session.commit()
        await self._session.refresh(rule)
        return rule

    async def get_rule(self, rule_id: uuid_mod.UUID) -> DiscoveryRule | None:
        """Get a rule by ID."""
        result = await self._session.execute(
            select(DiscoveryRule).where(DiscoveryRule.id == rule_id)
        )
        return result.scalar_one_or_none()

    async def list_rules(
        self,
        *,
        user_id: uuid_mod.UUID | None = None,
        include_disabled: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> list[DiscoveryRule]:
        """List rules, optionally filtered by user and enabled state."""
        query = select(DiscoveryRule)
        if user_id is not None:
            query = query.where(
                (DiscoveryRule.user_id == user_id) | (DiscoveryRule.user_id.is_(None))
            )
        if not include_disabled:
            query = query.where(DiscoveryRule.enabled.is_(True))
        query = query.order_by(DiscoveryRule.created_at.desc()).limit(limit).offset(offset)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def toggle_rule(self, rule_id: uuid_mod.UUID) -> bool | None:
        """Toggle rule enabled state. Returns new state or None if not found."""
        rule = await self.get_rule(rule_id)
        if not rule:
            return None
        rule.enabled = not rule.enabled
        rule.updated_at = datetime.now(UTC)
        await self._session.commit()
        return rule.enabled

    async def update_rule(
        self,
        rule_id: uuid_mod.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        conditions: list[dict[str, Any]] | None = None,
        priority: str | None = None,
        enabled: bool | None = None,
        tags: list[str] | None = None,
    ) -> DiscoveryRule | None:
        """Partial update of a custom rule. Returns None if not found."""
        rule = await self.get_rule(rule_id)
        if not rule:
            return None
        if name is not None:
            rule.name = name
        if description is not None:
            rule.description = description
        if conditions is not None:
            rule.conditions = conditions  # type: ignore[assignment]  # SQLAlchemy JSON column accepts list[dict] at runtime
        if priority is not None:
            rule.priority = priority
        if enabled is not None:
            rule.enabled = enabled
        if tags is not None:
            rule.tags = tags
        rule.updated_at = datetime.now(UTC)
        await self._session.commit()
        await self._session.refresh(rule)
        return rule

    async def delete_rule(self, rule_id: uuid_mod.UUID) -> bool:
        """Delete a custom rule. Returns False if not found or is a preset."""
        rule = await self.get_rule(rule_id)
        if not rule or rule.is_preset:
            return False
        await self._session.delete(rule)
        await self._session.commit()
        return True

    # -- External POI --------------------------------------------------------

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

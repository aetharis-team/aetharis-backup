"""External POI persistence repository for the Discovery Engine.

Async SQLAlchemy CRUD for external POIs and POI-to-external matches.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.modules.discovery_engine.models import (
    ExternalPOI,
    POIExternalMatch,
)

if TYPE_CHECKING:
    import uuid as uuid_mod

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class ExternalPOIRepository:
    """Async CRUD repository for external POIs and POI-external matches."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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

"""External catalog matching integration for the Discovery Engine.

Bridges between POI positions and the shared CatalogMatcher to find
known objects from SIMBAD/VSX near discovered POIs.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from backend.modules.discovery_engine.models import POI
    from backend.modules.discovery_engine.poi_repository import POIRepository
    from backend.shared.external_catalogs.matcher import CatalogMatcher

logger = logging.getLogger(__name__)


@dataclass
class ExternalMatchResult:
    """Result of matching a POI against external catalogs."""

    external_id: str
    source: str
    name: str
    object_type: str | None
    ra: float
    dec: float
    magnitude: float | None
    separation_arcsec: float
    confidence: float
    extra_data: dict[str, Any] | None = None


class DiscoveryMatcher:
    """Match POIs against external catalogs (SIMBAD, VSX)."""

    def __init__(self, matcher: CatalogMatcher, poi_repo: POIRepository) -> None:
        self._matcher = matcher
        self._poi_repo = poi_repo

    async def match_poi(self, poi: POI) -> list[ExternalMatchResult]:
        """Match a single POI against external catalogs.

        Returns list of ExternalMatchResult, empty on errors.
        """
        try:
            cross_results = await self._matcher.match_position(
                poi.ra, poi.dec, radius_deg=0.05, max_sep_arcsec=10.0
            )
        except Exception as exc:
            logger.warning(
                "External catalog match failed for POI %s: %s", poi.id, exc, exc_info=True
            )
            return []

        results = []
        for cr in cross_results:
            m = cr.match
            results.append(
                ExternalMatchResult(
                    external_id=f"{m.source}:{m.name}",
                    source=m.source,
                    name=m.name,
                    object_type=m.object_type,
                    ra=m.ra,
                    dec=m.dec,
                    magnitude=m.magnitude,
                    separation_arcsec=cr.separation_arcsec,
                    confidence=cr.confidence,
                    extra_data=m.extra_data,
                )
            )

        return results

    async def match_pois_batch(self, pois: list[POI]) -> dict[str, list[ExternalMatchResult]]:
        """Match multiple POIs against external catalogs.

        Returns dict mapping source_id to match results.
        """
        results: dict[str, list[ExternalMatchResult]] = {}

        for poi in pois:
            matches = await self.match_poi(poi)
            if matches:
                results[poi.source_id] = matches

        return results

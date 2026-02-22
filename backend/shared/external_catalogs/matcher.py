"""Generic catalog crossmatch using adapter pattern."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.shared.external_catalogs.base import ExternalCatalogSource, ExternalMatch


@dataclass
class CrossMatchResult:
    """A single crossmatch result with separation and confidence."""

    match: ExternalMatch
    separation_arcsec: float
    confidence: float  # 0-1


class CatalogMatcher:
    """Crossmatch positions against multiple external catalog adapters."""

    def __init__(self, sources: list[ExternalCatalogSource]) -> None:
        self._sources = sources

    async def match_position(
        self,
        ra: float,
        dec: float,
        radius_deg: float = 0.05,
        max_sep_arcsec: float = 10.0,
    ) -> list[CrossMatchResult]:
        results: list[CrossMatchResult] = []

        for source in self._sources:
            matches = await source.query_region(ra, dec, radius_deg)
            for m in matches:
                sep_deg = _angular_separation(ra, dec, m.ra, m.dec)
                sep_arcsec = sep_deg * 3600.0
                if sep_arcsec <= max_sep_arcsec:
                    results.append(
                        CrossMatchResult(
                            match=m,
                            separation_arcsec=sep_arcsec,
                            confidence=_compute_confidence(sep_arcsec),
                        )
                    )

        results.sort(key=lambda r: r.separation_arcsec)
        return results

    async def match_positions_batch(
        self,
        positions: list[tuple[float, float]],
        radius_deg: float = 0.05,
        max_sep_arcsec: float = 10.0,
    ) -> dict[int, list[CrossMatchResult]]:
        results: dict[int, list[CrossMatchResult]] = {}
        for idx, (ra, dec) in enumerate(positions):
            matches = await self.match_position(ra, dec, radius_deg, max_sep_arcsec)
            if matches:
                results[idx] = matches
        return results


def _compute_confidence(sep_arcsec: float) -> float:
    if sep_arcsec <= 2.0:
        return 0.95
    if sep_arcsec <= 5.0:
        return 0.70
    if sep_arcsec <= 10.0:
        return 0.40
    return 0.10


def _angular_separation(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    """Haversine angular separation in degrees."""
    dec1 = max(-90.0, min(90.0, dec1))
    dec2 = max(-90.0, min(90.0, dec2))
    ra1_r, dec1_r = math.radians(ra1), math.radians(dec1)
    ra2_r, dec2_r = math.radians(ra2), math.radians(dec2)
    dra = ra2_r - ra1_r
    ddec = dec2_r - dec1_r
    a = math.sin(ddec / 2) ** 2 + math.cos(dec1_r) * math.cos(dec2_r) * math.sin(dra / 2) ** 2
    return math.degrees(2.0 * math.asin(min(math.sqrt(a), 1.0)))

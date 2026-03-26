"""SIMBAD catalog adapter -- cone search and name resolution."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import astropy.units as u
from astropy.coordinates import SkyCoord
from astroquery.simbad import Simbad as SimbadQuery

from backend.shared.external_catalogs.base import (
    CatalogError,
    ExternalCatalogSource,
    ExternalMatch,
    _is_network_error,
)

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

CACHE_SOURCE = "simbad"
DEFAULT_CACHE_TTL = 86400  # 24h


def _get_coord(row: object, columns: object, primary: str, fallback: str) -> float | None:
    """Extract a coordinate value from a SIMBAD row, trying primary then fallback column."""
    if primary in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
        return float(row[primary])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
    if fallback in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
        return float(row[fallback])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
    return None


def _get_magnitude(row: object, columns: object, mag_cols: tuple[str, ...]) -> float | None:
    """Extract the first valid magnitude value from a row."""
    for mag_col in mag_cols:
        if mag_col in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            try:
                val = float(row[mag_col])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
                if val == val:  # not NaN
                    return val
            except (ValueError, TypeError):
                pass
    return None


class SimbadCatalogSource(ExternalCatalogSource):
    """Query SIMBAD for astronomical objects via astroquery."""

    def __init__(self, cache: RedisCache) -> None:
        self._cache = cache

    @property
    def source_name(self) -> str:
        return "simbad"

    def _cache_key(self, prefix: str, *parts: object) -> str:
        return f"{prefix}:{':'.join(str(p) for p in parts)}"

    async def query_region(
        self,
        ra: float,
        dec: float,
        radius_deg: float = 0.05,
        limit: int = 100,
    ) -> list[ExternalMatch]:
        key = self._cache_key("region", ra, dec, radius_deg, limit)

        cached = await self._cache.get(CACHE_SOURCE, key)
        if cached is not None:
            return [ExternalMatch(**m) for m in cached]

        try:
            matches = await self._do_query_region(ra, dec, radius_deg, limit)

            if matches:
                await self._cache.set(
                    CACHE_SOURCE,
                    key,
                    [m.to_dict() for m in matches],
                    ttl=DEFAULT_CACHE_TTL,
                )

            return matches

        except Exception as e:
            if isinstance(e, (ConnectionError, TimeoutError)) or _is_network_error(e):
                return await self._serve_stale_or_raise(key, e)
            raise

    async def _serve_stale_or_raise(self, key: str, exc: Exception) -> list[ExternalMatch]:
        """Return stale cache if available, otherwise raise CatalogError."""
        stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
        if stale is not None:
            logger.warning("SIMBAD: using stale cache for region query")
            return [ExternalMatch(**m) for m in stale]
        raise CatalogError(f"SIMBAD service unavailable: {exc}") from exc

    async def _serve_stale_name_or_raise(self, key: str, exc: Exception) -> ExternalMatch | None:
        """Return stale cache for name lookup if available, otherwise raise CatalogError."""
        stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
        if stale is not None:
            logger.warning("SIMBAD: using stale cache for name lookup")
            return ExternalMatch(**stale)
        raise CatalogError(f"SIMBAD service unavailable: {exc}") from exc

    async def _do_query_region(
        self,
        ra: float,
        dec: float,
        radius_deg: float,
        limit: int,
    ) -> list[ExternalMatch]:
        def _sync() -> list[ExternalMatch]:
            simbad = SimbadQuery()
            simbad.TIMEOUT = 60
            simbad.ROW_LIMIT = limit
            simbad.add_votable_fields("otypes", "flux(V)", "flux(B)")

            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg))
            result = simbad.query_region(coord, radius=radius_deg * u.deg)

            if result is None or len(result) == 0:
                return []

            return self._parse_table(result)

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _sync)

    async def search_by_name(self, name: str) -> ExternalMatch | None:
        key = self._cache_key("name", name)

        cached = await self._cache.get(CACHE_SOURCE, key)
        if cached is not None:
            return ExternalMatch(**cached)

        try:
            match = await self._do_search_by_name(name)

            if match is not None:
                await self._cache.set(
                    CACHE_SOURCE,
                    key,
                    match.to_dict(),
                    ttl=DEFAULT_CACHE_TTL,
                )

            return match

        except Exception as e:
            if isinstance(e, (ConnectionError, TimeoutError)) or _is_network_error(e):
                return await self._serve_stale_name_or_raise(key, e)
            raise

    async def _do_search_by_name(self, name: str) -> ExternalMatch | None:
        def _sync() -> ExternalMatch | None:
            simbad = SimbadQuery()
            simbad.TIMEOUT = 60
            simbad.add_votable_fields("otypes", "flux(V)", "flux(B)")

            result = simbad.query_object(name)
            if result is None or len(result) == 0:
                return None

            row = result[0]
            columns = result.columns
            return self._parse_row(row, columns)

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _sync)

    def _parse_table(self, table: object) -> list[ExternalMatch]:
        columns = table.columns  # type: ignore[attr-defined]  # astropy Table has no type stubs; runtime attribute access required
        matches: list[ExternalMatch] = []
        for row in table:  # type: ignore[attr-defined]  # astropy Table has no type stubs; runtime iteration required
            try:
                match = self._parse_row(row, columns)
                if match is not None:
                    matches.append(match)
            except (KeyError, ValueError, TypeError) as e:
                logger.debug("Skipping SIMBAD row: %s", e)
        return matches

    @staticmethod
    def _parse_row(row: object, columns: object) -> ExternalMatch | None:
        main_id = str(row["MAIN_ID"]).strip()  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required

        row_ra = _get_coord(row, columns, "RA_d", "ra")
        if row_ra is None:
            return None

        row_dec = _get_coord(row, columns, "DEC_d", "dec")
        if row_dec is None:
            return None

        obj_type: str | None = None
        if "OTYPES" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            obj_type = str(row["OTYPES"]).strip()  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
        elif "OTYPE" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            obj_type = str(row["OTYPE"]).strip()  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required

        mag = _get_magnitude(row, columns, ("FLUX_V", "FLUX_B"))

        # Determine which photometric band the magnitude comes from
        magnitude_band: str | None = None
        if mag is not None:
            flux_v = _get_magnitude(row, columns, ("FLUX_V",))
            magnitude_band = "V" if flux_v is not None else "B"

        extra_data: dict[str, Any] | None = None
        if magnitude_band is not None:
            extra_data = {"magnitude_band": magnitude_band}

        return ExternalMatch(
            name=main_id,
            ra=row_ra,
            dec=row_dec,
            magnitude=mag,
            object_type=obj_type or "Unknown",
            source="simbad",
            extra_data=extra_data,
        )

"""SIMBAD catalog adapter -- cone search and name resolution."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

import astropy.units as u
from astropy.coordinates import SkyCoord
from astroquery.simbad import Simbad as SimbadQuery

from backend.shared.external_catalogs.base import CatalogError, ExternalCatalogSource, ExternalMatch

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

CACHE_SOURCE = "simbad"
DEFAULT_CACHE_TTL = 86400  # 24h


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

        except (ConnectionError, TimeoutError) as e:
            stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
            if stale is not None:
                logger.warning("SIMBAD: using stale cache for region query")
                return [ExternalMatch(**m) for m in stale]
            raise CatalogError(f"SIMBAD service unavailable: {e}") from e

        except Exception as e:
            error_msg = str(e).lower()
            if "connection" in error_msg or "timeout" in error_msg or "refused" in error_msg:
                stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
                if stale is not None:
                    logger.warning("SIMBAD: using stale cache for region query")
                    return [ExternalMatch(**m) for m in stale]
                raise CatalogError(f"SIMBAD service unavailable: {e}") from e
            logger.error("SIMBAD query_region failed: %s", e)
            return []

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
            logger.error("SIMBAD search_by_name failed for '%s': %s", name, e)
            return None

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

        if "RA_d" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            row_ra = float(row["RA_d"])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
        elif "ra" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            row_ra = float(row["ra"])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
        else:
            return None

        if "DEC_d" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            row_dec = float(row["DEC_d"])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
        elif "dec" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            row_dec = float(row["dec"])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
        else:
            return None

        obj_type: str | None = None
        if "OTYPES" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            obj_type = str(row["OTYPES"]).strip()  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
        elif "OTYPE" in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
            obj_type = str(row["OTYPE"]).strip()  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required

        mag: float | None = None
        for mag_col in ("FLUX_V", "FLUX_B"):
            if mag_col in columns:  # type: ignore[operator]  # SIMBAD columns typed as object; no typed API, membership test required
                try:
                    val = float(row[mag_col])  # type: ignore[index]  # SIMBAD row typed as object; no typed API, runtime index access required
                    if val == val:  # not NaN
                        mag = val
                        break
                except (ValueError, TypeError):
                    pass

        return ExternalMatch(
            name=main_id,
            ra=row_ra,
            dec=row_dec,
            magnitude=mag,
            object_type=obj_type or "Unknown",
            source="simbad",
        )

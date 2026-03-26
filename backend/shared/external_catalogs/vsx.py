"""VSX (Variable Star Index) catalog adapter via VizieR B/vsx/vsx."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import astropy.units as u
from astropy.coordinates import SkyCoord
from astroquery.vizier import Vizier

from backend.shared.external_catalogs.base import (
    CatalogError,
    ExternalCatalogSource,
    ExternalMatch,
    _is_network_error,
)

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

CACHE_SOURCE = "vsx"
DEFAULT_CACHE_TTL = 86400  # 24h
VSX_CATALOG = "B/vsx/vsx"
VSX_COLUMNS = ["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"]


class VSXCatalogSource(ExternalCatalogSource):
    """Query VSX for variable stars via VizieR."""

    def __init__(self, cache: RedisCache) -> None:
        self._cache = cache

    @property
    def source_name(self) -> str:
        return "vsx"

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
            logger.warning("VSX: using stale cache for region query")
            return [ExternalMatch(**m) for m in stale]
        raise CatalogError(f"VSX service unavailable: {exc}") from exc

    async def _serve_stale_name_or_raise(
        self, key: str, name: str, exc: Exception
    ) -> ExternalMatch | None:
        """Return stale cache for name lookup if available, otherwise raise CatalogError."""
        stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
        if stale is not None:
            logger.warning("VSX: using stale cache for name lookup '%s'", name)
            return ExternalMatch(**stale)
        raise CatalogError(f"VSX service unavailable for '{name}': {exc}") from exc

    async def _do_query_region(
        self,
        ra: float,
        dec: float,
        radius_deg: float,
        limit: int,
    ) -> list[ExternalMatch]:
        def _sync() -> list[ExternalMatch]:
            v = Vizier(columns=VSX_COLUMNS, row_limit=limit, timeout=60)
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg))
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=VSX_CATALOG)

            if result is None or len(result) == 0:
                return []

            return self._parse_table(result[0])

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
                return await self._serve_stale_name_or_raise(key, name, e)
            raise

    async def _do_search_by_name(self, name: str) -> ExternalMatch | None:
        def _sync() -> ExternalMatch | None:
            v = Vizier(columns=VSX_COLUMNS, row_limit=1, timeout=60)
            result = v.query_constraints(catalog=VSX_CATALOG, Name=name)

            if result is None or len(result) == 0:
                return None

            table = result[0]
            if len(table) == 0:
                return None

            matches = self._parse_table(table)
            return matches[0] if matches else None

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _sync)

    @staticmethod
    def _get_magnitude(row: object, columns: object) -> float | None:
        """Extract first valid magnitude from max/min columns."""
        for mag_col in ("max", "min"):
            if mag_col in columns:  # type: ignore[operator]  # astropy Table columns has no type stubs
                try:
                    mag_val = float(row[mag_col])  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required
                    if mag_val == mag_val:  # not NaN
                        return mag_val
                except (ValueError, TypeError):
                    pass
        return None

    @staticmethod
    def _get_float_field(row: object, columns: object, col: str) -> float | None:
        """Extract a single float field from a row, returning None if absent or NaN."""
        if col not in columns:  # type: ignore[operator]  # astropy Table columns has no type stubs
            return None
        try:
            val = float(row[col])  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required
            if val != val:  # NaN check
                return None
            return val
        except (ValueError, TypeError):
            return None

    def _parse_table(self, table: object) -> list[ExternalMatch]:
        columns = table.columns  # type: ignore[attr-defined]  # astropy Table has no type stubs; runtime attribute access required
        matches: list[ExternalMatch] = []

        for row in table:  # type: ignore[attr-defined]  # astropy Table has no type stubs; runtime iteration required
            try:
                name = str(row["Name"]).strip()  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required
                row_ra = float(row["RAJ2000"])  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required
                row_dec = float(row["DEJ2000"])  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required

                var_type: str | None = None
                if "Type" in columns:
                    val = str(row["Type"]).strip()  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required
                    if val and val != "--":
                        var_type = val

                mag = self._get_magnitude(row, columns)
                oid = str(row["OID"]) if "OID" in columns else name  # type: ignore[index]  # VSX row typed as object; no typed API, runtime index access required

                # Extract individual scientific fields
                mag_max = self._get_float_field(row, columns, "max")
                mag_min = self._get_float_field(row, columns, "min")
                period = self._get_float_field(row, columns, "Period")

                extra_data: dict[str, Any] = {
                    "variability_type": var_type,
                    "external_id": f"VSX:{oid}",
                }
                if mag_max is not None:
                    extra_data["magnitude_max"] = mag_max
                if mag_min is not None:
                    extra_data["magnitude_min"] = mag_min
                if period is not None:
                    extra_data["period_days"] = period

                matches.append(
                    ExternalMatch(
                        name=name,
                        ra=row_ra,
                        dec=row_dec,
                        magnitude=mag,
                        object_type="Variable Star",
                        source="vsx",
                        extra_data=extra_data,
                    )
                )
            except (KeyError, ValueError, TypeError) as e:
                logger.debug("Skipping VSX row: %s", e)

        return matches

"""CatalogQueryService -- VizieR queries, crossmatch, SED, and catalog listing."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any

from backend.core.exceptions import (
    DomainValidationError,
    NotFoundError,
)
from backend.modules.cosmic_queries.response_builder import paginate_dataframe
from backend.modules.cosmic_queries.sed_calculator import compute_sed
from backend.shared.data_sources.vizier import CACHE_SOURCE as VIZIER_CACHE_SOURCE
from backend.shared.data_sources.vizier import DEFAULT_CACHE_TTL as VIZIER_CACHE_TTL
from backend.shared.data_sources.vizier import crossmatch_catalogs
from backend.shared.data_sources.vizier_catalogs import (
    CATALOG_CONFIGS,
    CATALOGS,
    CatalogInfoSchema,
    get_available_catalogs,
)

if TYPE_CHECKING:
    import pandas as pd

    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.vizier import VizierSource
    from backend.shared.schemas import DataProvenance

logger = logging.getLogger(__name__)

VALID_CATALOGS = set(CATALOGS.keys())
MAX_FETCH_LIMIT = 50_000


class CatalogQueryService:
    """Sub-service for astronomical catalog queries, crossmatch, and SED."""

    def __init__(self, vizier: VizierSource, cache: RedisCache) -> None:
        self._vizier = vizier
        self._cache = cache

    # -- Helpers ---------------------------------------------------------------

    @staticmethod
    def _sanitize_object_name(name: str) -> str:
        """Remove control chars, normalize whitespace, truncate."""
        name = re.sub(r"[\x00-\x1f]", "", name)
        name = " ".join(name.split())
        return name[:200]

    async def _get_vizier_provenance(
        self,
        catalog_name: str,
        ra: float,
        dec: float,
        radius: float,
        limit: int,
    ) -> DataProvenance | None:
        """Inspect the cache to build provenance for a VizieR query result."""
        from backend.shared.cache import CacheResult
        from backend.shared.schemas import DataProvenance

        try:
            key = self._vizier._cache_key(catalog_name, ra, dec, radius, limit)
            result = await self._cache.get_with_provenance(
                VIZIER_CACHE_SOURCE, key, allow_stale=True, ttl=VIZIER_CACHE_TTL
            )
            if isinstance(result, CacheResult) and isinstance(result.provenance, DataProvenance):
                return result.provenance.model_copy(
                    update={"source": f"vizier:{CATALOGS.get(catalog_name, catalog_name)}"}
                )
        except (AttributeError, TypeError):
            # Graceful degradation: provenance is best-effort
            pass
        return None

    # -- SED (Spectral Energy Distribution) ------------------------------------

    def build_sed(
        self,
        magnitudes: list[dict[str, Any]],
        teff: float | None = None,
    ) -> dict[str, Any]:
        """Build a spectral energy distribution from magnitudes.

        Wrapper around the pure sed_calculator.compute_sed function.
        """
        return compute_sed(magnitudes, teff=teff)

    # -- Catalog listing -------------------------------------------------------

    async def list_catalogs(self) -> dict[str, CatalogInfoSchema]:
        return get_available_catalogs()

    # -- Object resolution -----------------------------------------------------

    async def resolve_object(self, name: str) -> dict[str, Any] | None:
        clean_name = self._sanitize_object_name(name)
        return await self._vizier.resolve_object_name(clean_name)

    # -- Catalog export (raw DataFrame) ----------------------------------------

    async def query_catalog_dataframe(
        self,
        catalog_name: str,
        *,
        ra: float,
        dec: float,
        radius: float = 0.1,
    ) -> pd.DataFrame:
        """Query a catalog and return the raw DataFrame (no pagination).

        Used by the export endpoint to build VOTable / annotated CSV.
        """
        import pandas as _pd

        if catalog_name.lower() not in VALID_CATALOGS:
            raise NotFoundError(f"Unknown catalog: {catalog_name}")

        key = catalog_name.lower()
        df = await self._vizier.query_catalog(key, ra, dec, radius, MAX_FETCH_LIMIT)
        if not isinstance(df, _pd.DataFrame):
            return _pd.DataFrame()
        return df

    # -- Catalog queries -------------------------------------------------------

    async def query_catalog(
        self,
        catalog_name: str,
        *,
        ra: float,
        dec: float,
        radius: float = 0.1,
        limit: int = 500,
        offset: int = 0,
    ) -> dict[str, Any]:
        if catalog_name.lower() not in VALID_CATALOGS:
            raise NotFoundError(f"Unknown catalog: {catalog_name}")

        key = catalog_name.lower()
        df = await self._vizier.query_catalog(key, ra, dec, radius, MAX_FETCH_LIMIT)

        result = paginate_dataframe(df, offset, limit, MAX_FETCH_LIMIT, catalog=catalog_name)
        provenance = await self._get_vizier_provenance(key, ra, dec, radius, MAX_FETCH_LIMIT)
        if provenance is not None:
            result["provenance"] = provenance.model_dump(mode="json")
        return result

    async def query_multi(
        self,
        *,
        catalogs: list[str],
        ra: float,
        dec: float,
        radius: float = 0.1,
        limit: int = 500,
        offset: int = 0,
    ) -> dict[str, Any]:
        from backend.shared.schemas import merge_provenance

        if len(catalogs) > 10:
            raise DomainValidationError("Maximum 10 catalogs allowed")
        for cat in catalogs:
            if cat.lower() not in VALID_CATALOGS:
                raise NotFoundError(f"Unknown catalog: {cat}")

        results = await self._vizier.query_multiple_catalogs(
            catalogs, ra, dec, radius, MAX_FETCH_LIMIT
        )

        all_records: list[dict[str, Any]] = []
        for df in results.values():
            string_cols = set(df.select_dtypes(include=["object", "string"]).columns)
            records = df.fillna(dict.fromkeys(string_cols, "")).to_dict(orient="records")
            all_records.extend(
                {k: None if isinstance(v, float) and v != v else v for k, v in row.items()}
                for row in records
            )

        total_fetched = len(all_records)
        is_truncated = total_fetched >= MAX_FETCH_LIMIT
        has_more = (offset + limit) < total_fetched
        page = all_records[offset : offset + limit]

        provenances: list[DataProvenance] = []
        for cat in catalogs:
            prov = await self._get_vizier_provenance(cat.lower(), ra, dec, radius, MAX_FETCH_LIMIT)
            if prov is not None:
                provenances.append(prov)

        result: dict[str, Any] = {
            "success": True,
            "count": len(page),
            "total_fetched": total_fetched,
            "is_truncated": is_truncated,
            "has_more": has_more,
            "data": page,
        }
        if provenances:
            merged = merge_provenance(provenances) if len(provenances) > 1 else provenances[0]
            result["provenance"] = merged.model_dump(mode="json")
        return result

    # -- Crossmatch ------------------------------------------------------------

    async def crossmatch(
        self,
        *,
        ra: float,
        dec: float,
        radius: float = 0.1,
        limit: int = 500,
        offset: int = 0,
        max_sep_arcsec: float = 2.0,
        include_2mass: bool = True,
        include_sdss: bool = False,
        include_allwise: bool = False,
        include_panstarrs: bool = False,
        include_galex: bool = False,
        include_apass: bool = False,
        include_hipparcos: bool = False,
        include_all_columns: bool = False,
    ) -> dict[str, Any]:
        from backend.shared.schemas import merge_provenance

        base_df = await self._vizier.query_catalog("gaia", ra, dec, radius, MAX_FETCH_LIMIT)
        if base_df.empty:
            return paginate_dataframe(base_df, offset, limit, MAX_FETCH_LIMIT)

        catalog_flags = {
            "2mass": include_2mass,
            "sdss": include_sdss,
            "allwise": include_allwise,
            "panstarrs": include_panstarrs,
            "galex": include_galex,
            "apass": include_apass,
            "hipparcos": include_hipparcos,
        }

        queried_catalogs = ["gaia"]
        result_df = base_df
        for cat_name, should_include in catalog_flags.items():
            if should_include:
                cat_df = await self._vizier.query_catalog(
                    cat_name, ra, dec, radius, MAX_FETCH_LIMIT
                )
                if not cat_df.empty:
                    queried_catalogs.append(cat_name)
                    keep = (
                        None
                        if include_all_columns
                        else CATALOG_CONFIGS[cat_name].get("crossmatch_columns")
                    )
                    result_df = crossmatch_catalogs(
                        result_df,
                        cat_df,
                        max_sep_arcsec=max_sep_arcsec,
                        catalog_prefix=cat_name,
                        keep_columns=keep,
                    )

        result = paginate_dataframe(result_df, offset, limit, MAX_FETCH_LIMIT)

        provenances: list[DataProvenance] = []
        for cat in queried_catalogs:
            prov = await self._get_vizier_provenance(cat, ra, dec, radius, MAX_FETCH_LIMIT)
            if prov is not None:
                provenances.append(prov)
        if provenances:
            merged = merge_provenance(provenances) if len(provenances) > 1 else provenances[0]
            result["provenance"] = merged.model_dump(mode="json")
        return result

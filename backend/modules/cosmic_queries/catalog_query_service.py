"""CatalogQueryService -- VizieR queries, crossmatch, SED, and catalog listing."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any

import pandas as pd

from backend.core.exceptions import (
    NotFoundError,
    ValidationError,
)
from backend.modules.cosmic_queries.response_builder import paginate_dataframe
from backend.modules.cosmic_queries.sed_calculator import compute_sed
from backend.shared.data_sources.vizier import crossmatch_catalogs
from backend.shared.data_sources.vizier_catalogs import (
    CATALOGS,
    CatalogInfoSchema,
    get_available_catalogs,
)

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.vizier import VizierSource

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

        df = await self._vizier.query_catalog(
            catalog_name.lower(), ra, dec, radius, MAX_FETCH_LIMIT
        )

        return paginate_dataframe(df, offset, limit, MAX_FETCH_LIMIT, catalog=catalog_name)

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
        if len(catalogs) > 10:
            raise ValidationError("Maximum 10 catalogs allowed")
        for cat in catalogs:
            if cat.lower() not in VALID_CATALOGS:
                raise NotFoundError(f"Unknown catalog: {cat}")

        results = await self._vizier.query_multiple_catalogs(
            catalogs, ra, dec, radius, MAX_FETCH_LIMIT
        )

        combined = pd.concat(results.values(), ignore_index=True) if results else pd.DataFrame()
        return paginate_dataframe(combined, offset, limit, MAX_FETCH_LIMIT)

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
    ) -> dict[str, Any]:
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

        result_df = base_df
        for cat_name, should_include in catalog_flags.items():
            if should_include:
                cat_df = await self._vizier.query_catalog(
                    cat_name, ra, dec, radius, MAX_FETCH_LIMIT
                )
                if not cat_df.empty:
                    result_df = crossmatch_catalogs(
                        result_df,
                        cat_df,
                        max_sep_arcsec=max_sep_arcsec,
                        catalog_prefix=cat_name,
                    )

        return paginate_dataframe(result_df, offset, limit, MAX_FETCH_LIMIT)

"""CatalogService -- thin facade that delegates to sub-services."""

from __future__ import annotations

import uuid  # noqa: TC003
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from backend.modules.cosmic_queries.catalog_intelligence_service import (
    CatalogIntelligenceService,
)
from backend.modules.cosmic_queries.catalog_query_service import (
    MAX_FETCH_LIMIT,  # noqa: F401  -- re-exported for backward compat
    CatalogQueryService,
)
from backend.modules.cosmic_queries.history_service import CatalogHistoryService

if TYPE_CHECKING:
    import pandas as pd
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery
    from backend.shared.anomaly import AnomalyService
    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.satellite_repository import SatelliteRepository
    from backend.shared.data_sources.vizier import VizierSource
    from backend.shared.data_sources.vizier_catalogs import CatalogInfoSchema
    from backend.shared.llm.client import LLMClient

AnomalyServiceFactory = Callable[[], Awaitable["AnomalyService"]]


class CatalogService:
    """Facade -- delegates to CatalogQueryService, CatalogIntelligenceService, CatalogHistoryService."""

    def __init__(
        self,
        vizier: VizierSource,
        cache: RedisCache,
        db: AsyncSession,
        llm: LLMClient | None = None,
        anomaly_factory: AnomalyServiceFactory | None = None,
        satellite_repo: SatelliteRepository | None = None,
    ) -> None:
        self._query = CatalogQueryService(vizier, cache, satellite_repo=satellite_repo)
        self._intelligence = CatalogIntelligenceService(llm, anomaly_factory, vizier)
        self._history = CatalogHistoryService(db)

        # Expose internal state so tests that access _anomaly_factory directly keep working.
        self._anomaly_factory = anomaly_factory

    # -- CatalogQueryService delegates -----------------------------------------

    @staticmethod
    def _sanitize_object_name(name: str) -> str:
        return CatalogQueryService._sanitize_object_name(name)

    def build_sed(
        self,
        magnitudes: list[dict[str, Any]],
        teff: float | None = None,
    ) -> dict[str, Any]:
        return self._query.build_sed(magnitudes, teff=teff)

    async def list_catalogs(self) -> dict[str, CatalogInfoSchema]:
        return await self._query.list_catalogs()

    async def resolve_object(self, name: str) -> dict[str, Any] | None:
        return await self._query.resolve_object(name)

    async def query_catalog_dataframe(
        self,
        catalog_name: str,
        *,
        ra: float,
        dec: float,
        radius: float = 0.1,
    ) -> pd.DataFrame:
        return await self._query.query_catalog_dataframe(
            catalog_name, ra=ra, dec=dec, radius=radius
        )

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
        return await self._query.query_catalog(
            catalog_name, ra=ra, dec=dec, radius=radius, limit=limit, offset=offset
        )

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
        return await self._query.query_multi(
            catalogs=catalogs, ra=ra, dec=dec, radius=radius, limit=limit, offset=offset
        )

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
        return await self._query.crossmatch(
            ra=ra,
            dec=dec,
            radius=radius,
            limit=limit,
            offset=offset,
            max_sep_arcsec=max_sep_arcsec,
            include_2mass=include_2mass,
            include_sdss=include_sdss,
            include_allwise=include_allwise,
            include_panstarrs=include_panstarrs,
            include_galex=include_galex,
            include_apass=include_apass,
            include_hipparcos=include_hipparcos,
            include_all_columns=include_all_columns,
        )

    # -- CatalogIntelligenceService delegates -----------------------------------

    async def interpret_query(
        self, query: str, _context: dict[str, Any] | None = None, *, lang: str = "en"
    ) -> dict[str, Any]:
        return await self._intelligence.interpret_query(
            query, _context, resolve_object=self.resolve_object, lang=lang
        )

    async def get_llm_status(self) -> dict[str, Any]:
        return await self._intelligence.get_llm_status()

    async def interpret_anomaly(
        self, anomaly: dict[str, Any], *, lang: str = "en"
    ) -> dict[str, Any]:
        return await self._intelligence.interpret_anomaly(anomaly, lang=lang)

    async def detect_anomalies(
        self,
        data: list[dict[str, Any]],
        *,
        sigma_threshold: float = 3.0,
        detect_photometric: bool = True,
        detect_astrometric: bool = True,
        detect_color: bool = True,
        detect_missing: bool = True,
    ) -> dict[str, Any]:
        return await self._intelligence.detect_anomalies(
            data,
            sigma_threshold=sigma_threshold,
            detect_photometric=detect_photometric,
            detect_astrometric=detect_astrometric,
            detect_color=detect_color,
            detect_missing=detect_missing,
        )

    # -- CatalogHistoryService delegates ----------------------------------------

    async def _ensure_history_capacity(self, user_id: uuid.UUID) -> None:
        await self._history._ensure_history_capacity(user_id)

    async def save_single_query_history(
        self,
        *,
        user_id: uuid.UUID,
        catalog_name: str,
        ra: float,
        dec: float,
        query_params: dict[str, Any],
        result_count: int,
    ) -> QueryHistory:
        return await self._history.save_single_query_history(
            user_id=user_id,
            catalog_name=catalog_name,
            ra=ra,
            dec=dec,
            query_params=query_params,
            result_count=result_count,
        )

    async def save_multi_query_history(
        self,
        *,
        user_id: uuid.UUID,
        catalogs: list[str],
        ra: float,
        dec: float,
        query_params: dict[str, Any],
        result_count: int,
    ) -> QueryHistory:
        return await self._history.save_multi_query_history(
            user_id=user_id,
            catalogs=catalogs,
            ra=ra,
            dec=dec,
            query_params=query_params,
            result_count=result_count,
        )

    async def save_crossmatch_history(
        self,
        *,
        user_id: uuid.UUID,
        ra: float,
        dec: float,
        query_params: dict[str, Any],
        result_count: int,
        max_sep_arcsec: float,
    ) -> QueryHistory:
        return await self._history.save_crossmatch_history(
            user_id=user_id,
            ra=ra,
            dec=dec,
            query_params=query_params,
            result_count=result_count,
            max_sep_arcsec=max_sep_arcsec,
        )

    async def list_history(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 100,
        offset: int = 0,
        search: str | None = None,
    ) -> list[QueryHistory]:
        return await self._history.list_history(user_id, limit=limit, offset=offset, search=search)

    async def toggle_favorite(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        return await self._history.toggle_favorite(entry_id, user_id)

    async def archive_history(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self._history.archive_history(entry_id, user_id)

    async def rename_history(
        self, entry_id: uuid.UUID, user_id: uuid.UUID, label: str
    ) -> QueryHistory:
        return await self._history.rename_history(entry_id, user_id, label)

    async def list_saved_queries(
        self, user_id: uuid.UUID, *, limit: int = 100, offset: int = 0
    ) -> list[SavedQuery]:
        return await self._history.list_saved_queries(user_id, limit=limit, offset=offset)

    async def create_saved_query(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str | None,
        query_params: dict[str, Any],
    ) -> SavedQuery:
        return await self._history.create_saved_query(
            user_id=user_id,
            name=name,
            description=description,
            query_params=query_params,
        )

    async def delete_saved_query(self, query_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self._history.delete_saved_query(query_id, user_id)

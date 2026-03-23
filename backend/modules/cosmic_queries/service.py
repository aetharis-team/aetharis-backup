"""CatalogService -- orchestrates VizieR queries, crossmatch, LLM, and history."""

from __future__ import annotations

import logging
import re
import uuid  # noqa: TC003
from typing import TYPE_CHECKING, Any

from backend.core.config import get_settings
from backend.core.exceptions import ConflictError, NotFoundError, ValidationError
from backend.modules.cosmic_queries.history_repository import HistoryRepository
from backend.modules.cosmic_queries.label_builder import (
    build_crossmatch_meta,
    build_multi_meta,
    build_single_meta,
)
from backend.modules.cosmic_queries.saved_query_repository import SavedQueryRepository
from backend.modules.cosmic_queries.sed_calculator import compute_sed
from backend.shared.anomaly_service import AnomalyService
from backend.shared.data_sources.vizier import crossmatch_catalogs
from backend.shared.data_sources.vizier_catalogs import (
    CATALOGS,
    CatalogInfoSchema,
    get_available_catalogs,
)
from backend.shared.formula_provider import FormulaProvider
from backend.shared.llm.agents import interpret_anomaly as llm_interpret_anomaly
from backend.shared.llm.agents import parse_user_intent

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery
    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.vizier import VizierSource
    from backend.shared.llm.client import LLMClient

logger = logging.getLogger(__name__)

VALID_CATALOGS = set(CATALOGS.keys())
MAX_FETCH_LIMIT = 50_000


class CatalogService:
    """Service layer for astronomical catalog queries."""

    def __init__(
        self,
        vizier: VizierSource,
        cache: RedisCache,
        db: AsyncSession,
        llm: LLMClient | None = None,
    ) -> None:
        self._vizier = vizier
        self._cache = cache
        self._db = db
        self._llm = llm
        self._history_repo = HistoryRepository(db)
        self._saved_repo = SavedQueryRepository(db)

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

        if df.empty:
            return {
                "success": True,
                "count": 0,
                "total_fetched": 0,
                "is_truncated": False,
                "data": [],
                "catalog": catalog_name,
            }

        total_fetched = len(df)
        is_truncated = total_fetched >= MAX_FETCH_LIMIT
        df = df.iloc[offset : offset + limit]
        df = df.fillna("")
        records = df.to_dict(orient="records")

        return {
            "success": True,
            "count": len(records),
            "total_fetched": total_fetched,
            "is_truncated": is_truncated,
            "data": records,
            "catalog": catalog_name,
        }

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

        all_records: list[dict[str, Any]] = []
        for _cat_name, df in results.items():
            df = df.fillna("")
            all_records.extend(df.to_dict(orient="records"))

        total_fetched = len(all_records)
        is_truncated = total_fetched >= MAX_FETCH_LIMIT
        all_records = all_records[offset : offset + limit]

        return {
            "success": True,
            "count": len(all_records),
            "total_fetched": total_fetched,
            "is_truncated": is_truncated,
            "data": all_records,
        }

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
            return {
                "success": True,
                "count": 0,
                "total_fetched": 0,
                "is_truncated": False,
                "data": [],
            }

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

        total_fetched = len(result_df)
        is_truncated = total_fetched >= MAX_FETCH_LIMIT
        result_df = result_df.iloc[offset : offset + limit]
        result_df = result_df.fillna("")
        records = result_df.to_dict(orient="records")

        return {
            "success": True,
            "count": len(records),
            "total_fetched": total_fetched,
            "is_truncated": is_truncated,
            "data": records,
        }

    # -- Natural language interpretation ----------------------------------------

    async def interpret_query(
        self, query: str, _context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Parse a natural-language query into structured search parameters."""
        if self._llm is None:
            from backend.shared.llm.agents import basic_intent_parsing

            intent_data = basic_intent_parsing(query)
        else:
            intent_data = await parse_user_intent(self._llm, query)

        result: dict[str, Any] = {
            "success": True,
            "intent": intent_data.get("intent"),
            "object_name": intent_data.get("object_name"),
            "ra": intent_data.get("ra"),
            "dec": intent_data.get("dec"),
            "radius_deg": intent_data.get("radius_deg"),
            "catalogs": intent_data.get("catalogs"),
            "resolved_coords": None,
            "adql": intent_data.get("adql"),
            "error": None,
        }

        # If an object was identified, resolve its coordinates via SIMBAD
        if result["intent"] == "search_object" and result["object_name"]:
            try:
                resolved = await self.resolve_object(result["object_name"])
                if resolved:
                    result["resolved_coords"] = {
                        "ra": resolved["ra"],
                        "dec": resolved["dec"],
                    }
                    result["ra"] = resolved["ra"]
                    result["dec"] = resolved["dec"]
                else:
                    result["error"] = f"Could not resolve object: {result['object_name']}"
            except Exception as e:
                logger.warning(
                    "Object resolution failed for %s: %s", result["object_name"], e, exc_info=True
                )
                result["error"] = f"Resolution failed: {e}"

        return result

    # -- LLM -------------------------------------------------------------------

    async def get_llm_status(self) -> dict[str, Any]:
        if self._llm is None:
            return {
                "available": False,
                "error": "No LLM configured.",
            }
        return await self._llm.get_status()

    async def interpret_anomaly(self, anomaly: dict[str, Any]) -> dict[str, Any]:
        if self._llm is None or not self._llm.is_available:
            return {
                "success": False,
                "error": "LLM not available",
            }
        try:
            result = await llm_interpret_anomaly(self._llm, anomaly)
            if not result or not result.strip():
                return {"success": False, "error": "LLM returned empty interpretation"}
            return {"success": True, "interpretation": result}
        except Exception as e:
            logger.error("LLM interpretation failed: %s", e, exc_info=True)
            return {"success": False, "error": "LLM interpretation failed"}

    # -- Anomaly detection -----------------------------------------------------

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
        """Delegate anomaly detection to AnomalyService."""
        provider = FormulaProvider(db=self._db)
        await provider.load("cosmic_queries")
        svc = AnomalyService(formulas=provider)
        return svc.analyze_crossmatch_data(
            data,
            sigma_threshold=sigma_threshold,
            detect_photometric=detect_photometric,
            detect_astrometric=detect_astrometric,
            detect_color=detect_color,
            detect_missing=detect_missing,
        )

    # -- History (typed save methods) ------------------------------------------

    async def _ensure_history_capacity(self, user_id: uuid.UUID) -> None:
        """Ensure there is room for a new history entry (FIFO archival)."""
        settings = get_settings()
        max_active = settings.history_max_active_entries

        count = await self._history_repo.get_active_count(user_id)
        if count >= max_active:
            oldest = await self._history_repo.get_oldest_non_favorite(user_id)
            if oldest is None:
                raise ConflictError(
                    "All active history entries are favorites. "
                    "Remove a favorite before adding new queries."
                )
            await self._history_repo.archive_by_id(oldest.id)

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
        """Save history for a single-catalog query."""
        meta = build_single_meta(catalog_name, ra, dec, result_count)

        await self._ensure_history_capacity(user_id)
        return await self._history_repo.create(
            user_id=user_id,
            catalog_type="single",
            catalog_name=catalog_name,
            query_params=query_params,
            result_count=result_count,
            display_label=meta.display_label,
            result_summary=meta.result_summary,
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
        """Save history for a multi-catalog query."""
        meta = build_multi_meta(catalogs, ra, dec, result_count)

        await self._ensure_history_capacity(user_id)
        return await self._history_repo.create(
            user_id=user_id,
            catalog_type="multi",
            catalog_name=",".join(catalogs),
            query_params=query_params,
            result_count=result_count,
            display_label=meta.display_label,
            result_summary=meta.result_summary,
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
        """Save history for a crossmatch query."""
        meta = build_crossmatch_meta(ra, dec, result_count, max_sep_arcsec)

        await self._ensure_history_capacity(user_id)
        return await self._history_repo.create(
            user_id=user_id,
            catalog_type="crossmatch",
            catalog_name="gaia+crossmatch",
            query_params=query_params,
            result_count=result_count,
            display_label=meta.display_label,
            result_summary=meta.result_summary,
        )

    # -- History passthrough ---------------------------------------------------

    async def list_history(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 100,
        offset: int = 0,
        search: str | None = None,
    ) -> list[QueryHistory]:
        return await self._history_repo.list(user_id, limit=limit, offset=offset, search=search)

    async def toggle_favorite(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        return await self._history_repo.toggle_favorite(entry_id, user_id)

    async def archive_history(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self._history_repo.archive(entry_id, user_id)

    async def rename_history(
        self, entry_id: uuid.UUID, user_id: uuid.UUID, label: str
    ) -> QueryHistory:
        return await self._history_repo.rename(entry_id, user_id, label)

    # -- Saved queries passthrough ---------------------------------------------

    async def list_saved_queries(self, user_id: uuid.UUID) -> list[SavedQuery]:
        return await self._saved_repo.list(user_id)

    async def create_saved_query(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str | None,
        query_params: dict[str, Any],
    ) -> SavedQuery:
        return await self._saved_repo.create(
            user_id=user_id,
            name=name,
            description=description,
            query_params=query_params,
        )

    async def delete_saved_query(self, query_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self._saved_repo.delete(query_id, user_id)

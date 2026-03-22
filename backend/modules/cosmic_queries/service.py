"""CatalogService -- orchestrates VizieR queries, crossmatch, LLM, and history."""

from __future__ import annotations

import logging
import re
import uuid  # noqa: TC003
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.exceptions import ConflictError, NotFoundError
from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery
from backend.shared.data_sources.vizier import crossmatch_catalogs
from backend.shared.data_sources.vizier_catalogs import (
    CATALOGS,
    CatalogInfoSchema,
    get_available_catalogs,
)
from backend.shared.llm.agents import interpret_anomaly as llm_interpret_anomaly
from backend.shared.llm.agents import parse_user_intent

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.vizier import VizierSource
    from backend.shared.llm.client import LLMClient

logger = logging.getLogger(__name__)

VALID_CATALOGS = set(CATALOGS.keys())

# -- SED zero-point table (band -> zero_flux_jy, effective_wavelength_um) ------

_SED_ZERO_POINTS: dict[str, tuple[float, float]] = {
    # Gaia
    "phot_g_mean_mag": (3228.75, 0.623),
    "phot_bp_mean_mag": (3552.01, 0.511),
    "phot_rp_mean_mag": (2554.95, 0.777),
    # 2MASS
    "j_mag": (1594.0, 1.235),
    "h_mag": (1024.0, 1.662),
    "k_mag": (666.7, 2.159),
    # SDSS (AB system: F0 = 3631 Jy)
    "sdss_u": (3631.0, 0.354),
    "sdss_g": (3631.0, 0.477),
    "sdss_r": (3631.0, 0.623),
    "sdss_i": (3631.0, 0.763),
    "sdss_z": (3631.0, 0.913),
    # WISE
    "w1_mag": (309.54, 3.368),
    "w2_mag": (171.79, 4.618),
    "w3_mag": (31.674, 12.082),
    "w4_mag": (8.363, 22.194),
    # GALEX
    "fuv_mag": (3631.0, 0.154),
    "nuv_mag": (3631.0, 0.232),
    # Johnson (APASS/Hipparcos)
    "apass_b": (4063.0, 0.442),
    "apass_v": (3636.0, 0.540),
    "hip_vmag": (3636.0, 0.540),
}

LN10 = 2.302585092994046


def compute_sed(
    magnitudes: list[dict[str, Any]],
    teff: float | None = None,
) -> dict[str, Any]:
    """Convert magnitudes to flux (Jy) for SED construction.

    Each magnitude dict: {"band": str, "value": float, "error": float|None}
    """
    import math

    wavelengths: list[float] = []
    fluxes: list[float] = []
    errors: list[float | None] = []
    bands: list[str] = []

    for entry in magnitudes:
        band = entry["band"]
        mag = entry["value"]
        mag_err = entry.get("error")

        zp = _SED_ZERO_POINTS.get(band)
        if zp is None:
            continue

        f0, wl = zp
        flux = f0 * math.pow(10, -0.4 * mag)
        err = (flux * 0.4 * LN10 * abs(mag_err)) if mag_err is not None else None

        wavelengths.append(wl)
        fluxes.append(flux)
        errors.append(err)
        bands.append(band)

    result: dict[str, Any] = {
        "wavelengths_um": wavelengths,
        "fluxes_jy": fluxes,
        "errors_jy": errors,
        "bands": bands,
    }

    # Optional blackbody fit
    if teff is not None and len(wavelengths) >= 2:
        bb_wl, bb_fl = _blackbody_curve(wavelengths, fluxes, teff)
        result["blackbody_wavelengths_um"] = bb_wl
        result["blackbody_fluxes_jy"] = bb_fl

    return result


def _blackbody_curve(
    obs_wl: list[float],
    obs_flux: list[float],
    teff: float,
    n_points: int = 100,
) -> tuple[list[float], list[float]]:
    """Generate a scaled Planck blackbody curve."""
    import math

    h = 6.626e-34
    c = 2.998e8
    k = 1.381e-23

    def planck_jy(wl_um: float) -> float:
        lam = wl_um * 1e-6
        exp_arg = (h * c) / (lam * k * teff)
        if exp_arg > 500:
            return 0.0
        b_lam = (2 * h * c * c) / (lam**5 * (math.exp(exp_arg) - 1))
        b_nu = b_lam * lam * lam / c
        return b_nu * 1e26

    # Compute scale factor (geometric mean ratio in log space)
    log_sum = 0.0
    count = 0
    for wl, fl in zip(obs_wl, obs_flux, strict=True):
        bb = planck_jy(wl)
        if bb > 0 and fl > 0:
            log_sum += math.log(fl / bb)
            count += 1
    scale = math.exp(log_sum / count) if count > 0 else 1.0

    # Generate curve
    wl_min = min(obs_wl) * 0.5
    wl_max = max(obs_wl) * 2.0
    log_min = math.log10(wl_min)
    log_max = math.log10(wl_max)
    step = (log_max - log_min) / (n_points - 1)

    bb_wl: list[float] = []
    bb_fl: list[float] = []
    for i in range(n_points):
        wl = 10 ** (log_min + i * step)
        fl = planck_jy(wl) * scale
        if fl > 0:
            bb_wl.append(round(wl, 6))
            bb_fl.append(round(fl, 6))

    return bb_wl, bb_fl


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

    # -- Helpers ---------------------------------------------------------------

    @staticmethod
    def _sanitize_object_name(name: str) -> str:
        """Remove control chars, normalize whitespace, truncate."""
        name = re.sub(r"[\x00-\x1f]", "", name)
        name = " ".join(name.split())
        return name[:200]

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

        fetch_limit = offset + limit
        df = await self._vizier.query_catalog(catalog_name.lower(), ra, dec, radius, fetch_limit)

        if df.empty:
            return {
                "success": True,
                "count": 0,
                "data": [],
                "catalog": catalog_name,
            }

        total_count = len(df)

        df = df.iloc[offset : offset + limit]

        df = df.fillna("")
        records = df.to_dict(orient="records")

        return {
            "success": True,
            "count": total_count,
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
        for cat in catalogs:
            if cat.lower() not in VALID_CATALOGS:
                raise NotFoundError(f"Unknown catalog: {cat}")

        fetch_limit = offset + limit
        results = await self._vizier.query_multiple_catalogs(catalogs, ra, dec, radius, fetch_limit)

        all_records: list[dict[str, Any]] = []
        for _cat_name, df in results.items():
            df = df.fillna("")
            all_records.extend(df.to_dict(orient="records"))

        total_count = len(all_records)

        all_records = all_records[offset : offset + limit]

        return {
            "success": True,
            "count": total_count,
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
        fetch_limit = offset + limit
        base_df = await self._vizier.query_catalog("gaia", ra, dec, radius, fetch_limit)
        if base_df.empty:
            return {"success": True, "count": 0, "data": []}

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
                cat_df = await self._vizier.query_catalog(cat_name, ra, dec, radius, fetch_limit)
                if not cat_df.empty:
                    result_df = crossmatch_catalogs(
                        result_df,
                        cat_df,
                        max_sep_arcsec=max_sep_arcsec,
                        catalog_prefix=cat_name,
                    )

        total_count = len(result_df)

        result_df = result_df.iloc[offset : offset + limit]

        result_df = result_df.fillna("")
        records = result_df.to_dict(orient="records")

        return {"success": True, "count": total_count, "data": records}

    # -- Natural language interpretation ----------------------------------------

    async def interpret_query(
        self, query: str, _context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Parse a natural-language query into structured search parameters."""
        if self._llm is None:
            from backend.shared.llm.agents import _basic_intent_parsing

            intent_data = _basic_intent_parsing(query)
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
                logger.warning("Object resolution failed for %s: %s", result["object_name"], e)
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

    # -- History ---------------------------------------------------------------

    async def save_query_history(
        self,
        *,
        user_id: uuid.UUID,
        catalog_type: str,
        catalog_name: str,
        query_params: dict[str, Any],
        result_count: int,
        display_label: str,
        result_summary: dict[str, Any] | None = None,
    ) -> QueryHistory:
        settings = get_settings()
        max_active = settings.history_max_active_entries

        # Lock active rows to prevent concurrent over-insertion
        active_rows = await self._db.execute(
            select(QueryHistory)
            .where(
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
            .with_for_update()
        )
        active_count = len(active_rows.all())

        if active_count >= max_active:
            # Find the oldest non-archived, non-favorite entry
            oldest_result = await self._db.execute(
                select(QueryHistory)
                .where(
                    QueryHistory.user_id == user_id,
                    QueryHistory.is_archived == False,  # noqa: E712
                    QueryHistory.is_favorite == False,  # noqa: E712
                )
                .order_by(QueryHistory.created_at.asc())
                .limit(1)
                .with_for_update()
            )
            oldest = oldest_result.scalar_one_or_none()

            if oldest is None:
                raise ConflictError(
                    "All active history entries are favorites. "
                    "Remove a favorite before adding new queries."
                )

            oldest.is_archived = True

        entry = QueryHistory(
            user_id=user_id,
            catalog_type=catalog_type,
            catalog_name=catalog_name,
            query_params=query_params,
            result_count=result_count,
            display_label=display_label,
            result_summary=result_summary,
        )
        self._db.add(entry)
        await self._db.commit()
        await self._db.refresh(entry)
        return entry

    async def list_history(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 100,
        offset: int = 0,
        search: str | None = None,
    ) -> list[QueryHistory]:
        stmt = (
            select(QueryHistory)
            .where(
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
            .order_by(QueryHistory.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(QueryHistory.display_label.ilike(f"%{escaped}%"))
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def toggle_favorite(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.is_favorite = not entry.is_favorite
        await self._db.commit()
        return entry.is_favorite

    async def archive_history(self, entry_id: uuid.UUID, user_id: uuid.UUID) -> None:
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.is_archived = True
        await self._db.commit()

    async def rename_history(
        self, entry_id: uuid.UUID, user_id: uuid.UUID, label: str
    ) -> QueryHistory:
        result = await self._db.execute(
            select(QueryHistory).where(
                QueryHistory.id == entry_id,
                QueryHistory.user_id == user_id,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise NotFoundError("History entry not found")
        entry.display_label = label
        await self._db.commit()
        await self._db.refresh(entry)
        return entry

    # -- Saved queries ---------------------------------------------------------

    async def list_saved_queries(self, user_id: uuid.UUID) -> list[SavedQuery]:
        result = await self._db.execute(
            select(SavedQuery)
            .where(SavedQuery.user_id == user_id)
            .order_by(SavedQuery.created_at.desc())
        )
        return list(result.scalars().all())

    async def create_saved_query(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str | None,
        query_params: dict[str, Any],
    ) -> SavedQuery:
        sq = SavedQuery(
            user_id=user_id,
            name=name,
            description=description,
            query_params=query_params,
        )
        self._db.add(sq)
        await self._db.commit()
        await self._db.refresh(sq)
        return sq

    async def delete_saved_query(self, query_id: uuid.UUID, user_id: uuid.UUID) -> None:
        result = await self._db.execute(
            select(SavedQuery).where(
                SavedQuery.id == query_id,
                SavedQuery.user_id == user_id,
            )
        )
        sq = result.scalar_one_or_none()
        if not sq:
            raise NotFoundError("Saved query not found")
        await self._db.delete(sq)
        await self._db.commit()

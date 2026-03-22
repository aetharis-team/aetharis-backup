"""API router for the Cosmic Queries module."""

from __future__ import annotations

import logging
import uuid  # noqa: TC003
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from backend.core.config import get_settings
from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.exceptions import NotFoundError
from backend.core.middleware import RateLimitDep
from backend.modules.cosmic_queries.schemas import (
    AnomalyRequest,
    AnomalyResponse,
    CatalogsResponse,
    FavoriteResponse,
    HistoryLabelUpdate,
    InterpretAnomalyRequest,
    InterpretAnomalyResponse,
    InterpretQueryRequest,
    InterpretQueryResponse,
    LLMStatusResponse,
    ObjectResolveResponse,
    QueryHistoryResponse,
    QueryResponse,
    SavedQueryCreate,
    SavedQueryResponse,
    SEDRequest,
    SEDResponse,
)
from backend.modules.cosmic_queries.service import CatalogService, compute_sed
from backend.shared.anomaly_service import AnomalyService
from backend.shared.data_sources.vizier import VizierSource
from backend.shared.formula_provider import FormulaProvider
from backend.shared.llm.client import get_lms_client

if TYPE_CHECKING:
    import lmstudio as lms
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter()

_llm_rate_limit = RateLimitDep(lambda: get_settings().rate_limit_llm)


def _build_service(
    db: AsyncSession,
    cache: RedisCache,
    lms_client: lms.AsyncClient | None = None,
) -> CatalogService:
    """Build a CatalogService with real dependencies."""
    vizier = VizierSource(cache=cache)
    try:
        from backend.core.config import get_settings
        from backend.shared.llm.client import create_llm_client

        settings = get_settings()
        llm = create_llm_client(settings, lms_client=lms_client)
    except Exception as exc:
        logger.debug("LLM client init failed: %s", exc)
        llm = None
    return CatalogService(vizier=vizier, cache=cache, db=db, llm=llm)


async def _build_anomaly_service(db: AsyncSession) -> AnomalyService:
    """Build an AnomalyService with loaded formulas."""
    provider = FormulaProvider(db=db)
    await provider.load("cosmic_queries")
    return AnomalyService(formulas=provider)


# -- Catalogs ----------------------------------------------------------------


@router.get("/catalogs", response_model=CatalogsResponse)
async def list_catalogs(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> CatalogsResponse:
    svc = _build_service(db, cache)
    catalogs = await svc.list_catalogs()
    return CatalogsResponse(catalogs=catalogs)


@router.get("/resolve/{name}", response_model=ObjectResolveResponse)
async def resolve_object(
    name: str = Path(max_length=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> ObjectResolveResponse:
    svc = _build_service(db, cache)
    result = await svc.resolve_object(name)
    if result is None:
        raise NotFoundError(f"Object '{name}' not found")
    return ObjectResolveResponse(**result)


# -- Natural language interpretation -----------------------------------------


@router.post(
    "/query/interpret",
    response_model=InterpretQueryResponse,
    dependencies=[Depends(_llm_rate_limit)],
)
async def interpret_query(
    req: InterpretQueryRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    lms_client: lms.AsyncClient | None = Depends(get_lms_client),
) -> InterpretQueryResponse:
    svc = _build_service(db, cache, lms_client=lms_client)
    result = await svc.interpret_query(req.query, req.context)
    return InterpretQueryResponse(**result)


# -- Queries -----------------------------------------------------------------


@router.get("/query/multi", response_model=QueryResponse)
async def query_multi(
    ra: float = Query(..., ge=0, le=360),
    dec: float = Query(..., ge=-90, le=90),
    radius: float = Query(0.1, ge=0.001, le=5.0),
    limit: int = Query(500, ge=1, le=10000),
    offset: int = Query(0, ge=0, le=10000),
    catalogs: list[str] = Query(default=["gaia"]),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> QueryResponse:
    if len(catalogs) > 10:
        raise HTTPException(status_code=422, detail="Maximum 10 catalogs allowed")
    svc = _build_service(db, cache)
    result = await svc.query_multi(
        catalogs=catalogs, ra=ra, dec=dec, radius=radius, limit=limit, offset=offset
    )
    count = result.get("count", 0)
    try:
        await svc.save_query_history(
            user_id=user.id,
            catalog_type="multi",
            catalog_name=",".join(catalogs),
            query_params={
                "ra": ra,
                "dec": dec,
                "radius": radius,
                "limit": limit,
                "catalogs": catalogs,
            },
            result_count=count,
            display_label=f"Multi ({','.join(catalogs)}) @ RA={ra:.2f} Dec={dec:.2f}",
            result_summary={"count": count, "catalogs": catalogs},
        )
    except Exception:
        logger.warning("Failed to save query history", exc_info=True)
    return QueryResponse(**result)


@router.get("/query/{catalog_name}", response_model=QueryResponse)
async def query_catalog(
    catalog_name: str = Path(max_length=50),
    ra: float = Query(..., ge=0, le=360),
    dec: float = Query(..., ge=-90, le=90),
    radius: float = Query(0.1, ge=0.001, le=5.0),
    limit: int = Query(500, ge=1, le=10000),
    offset: int = Query(0, ge=0, le=10000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> QueryResponse:
    svc = _build_service(db, cache)
    result = await svc.query_catalog(
        catalog_name, ra=ra, dec=dec, radius=radius, limit=limit, offset=offset
    )
    count = result.get("count", 0)
    try:
        await svc.save_query_history(
            user_id=user.id,
            catalog_type="single",
            catalog_name=catalog_name,
            query_params={"ra": ra, "dec": dec, "radius": radius, "limit": limit},
            result_count=count,
            display_label=f"{catalog_name} @ RA={ra:.2f} Dec={dec:.2f}",
            result_summary={"count": count, "catalog": catalog_name},
        )
    except Exception:
        logger.warning("Failed to save query history", exc_info=True)
    return QueryResponse(**result)


# -- Crossmatch --------------------------------------------------------------


@router.get("/crossmatch", response_model=QueryResponse)
async def crossmatch(
    ra: float = Query(..., ge=0, le=360),
    dec: float = Query(..., ge=-90, le=90),
    radius: float = Query(0.1, ge=0.001, le=5.0),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0, le=10000),
    max_sep_arcsec: float = Query(2.0, ge=0.5, le=10.0),
    include_2mass: bool = Query(True),
    include_sdss: bool = Query(False),
    include_allwise: bool = Query(False),
    include_panstarrs: bool = Query(False),
    include_galex: bool = Query(False),
    include_apass: bool = Query(False),
    include_hipparcos: bool = Query(False),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> QueryResponse:
    svc = _build_service(db, cache)
    result = await svc.crossmatch(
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
    )
    count = result.get("count", 0)
    try:
        await svc.save_query_history(
            user_id=user.id,
            catalog_type="crossmatch",
            catalog_name="gaia+crossmatch",
            query_params={
                "ra": ra,
                "dec": dec,
                "radius": radius,
                "limit": limit,
                "max_sep_arcsec": max_sep_arcsec,
            },
            result_count=count,
            display_label=f"Crossmatch @ RA={ra:.2f} Dec={dec:.2f}",
            result_summary={"count": count, "max_sep_arcsec": max_sep_arcsec},
        )
    except Exception:
        logger.warning("Failed to save query history", exc_info=True)
    return QueryResponse(**result)


# -- Anomalies ---------------------------------------------------------------


@router.post("/anomalies", response_model=AnomalyResponse)
async def detect_anomalies(
    req: AnomalyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AnomalyResponse:
    svc = await _build_anomaly_service(db)
    result = svc.analyze_crossmatch_data(
        req.data,
        sigma_threshold=req.sigma_threshold,
        detect_photometric=req.detect_photometric,
        detect_astrometric=req.detect_astrometric,
        detect_color=req.detect_color,
        detect_missing=req.detect_missing,
    )
    return AnomalyResponse(**result)


@router.post(
    "/anomalies/interpret",
    response_model=InterpretAnomalyResponse,
    dependencies=[Depends(_llm_rate_limit)],
)
async def interpret_anomaly(
    req: InterpretAnomalyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    lms_client: lms.AsyncClient | None = Depends(get_lms_client),
) -> InterpretAnomalyResponse:
    svc = _build_service(db, cache, lms_client=lms_client)
    result = await svc.interpret_anomaly(req.anomaly)
    return InterpretAnomalyResponse(**result)


# -- SED (Spectral Energy Distribution) --------------------------------------


@router.post("/sed", response_model=SEDResponse)
async def build_sed(
    req: SEDRequest,
    user: User = Depends(get_current_user),
) -> SEDResponse:
    magnitudes = [m.model_dump() for m in req.magnitudes]
    result = compute_sed(magnitudes, teff=req.teff)
    return SEDResponse(**result)


# -- LLM status --------------------------------------------------------------


@router.get(
    "/llm/status", response_model=LLMStatusResponse, dependencies=[Depends(_llm_rate_limit)]
)
async def llm_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    lms_client: lms.AsyncClient | None = Depends(get_lms_client),
) -> LLMStatusResponse:
    svc = _build_service(db, cache, lms_client=lms_client)
    status = await svc.get_llm_status()
    return LLMStatusResponse(**status)


# -- History -----------------------------------------------------------------


@router.get("/history", response_model=list[QueryHistoryResponse])
async def get_history(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=10000),
    search: str | None = Query(default=None, max_length=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> list[QueryHistoryResponse]:
    svc = _build_service(db, cache)
    entries = await svc.list_history(user.id, limit=limit, offset=offset, search=search)
    return [QueryHistoryResponse.model_validate(e, from_attributes=True) for e in entries]


@router.post("/history/{entry_id}/favorite", response_model=FavoriteResponse)
async def toggle_favorite(
    entry_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, Any]:
    svc = _build_service(db, cache)
    is_fav = await svc.toggle_favorite(entry_id, user.id)
    return {"is_favorite": is_fav}


@router.delete("/history/{entry_id}", status_code=204)
async def delete_history_entry(
    entry_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> None:
    svc = _build_service(db, cache)
    await svc.archive_history(entry_id, user.id)


@router.patch("/history/{entry_id}", response_model=QueryHistoryResponse)
async def rename_history_entry(
    entry_id: uuid.UUID,
    body: HistoryLabelUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> QueryHistoryResponse:
    svc = _build_service(db, cache)
    entry = await svc.rename_history(entry_id, user.id, body.display_label)
    return QueryHistoryResponse.model_validate(entry, from_attributes=True)


# -- Saved queries -----------------------------------------------------------


@router.get("/saved-queries", response_model=list[SavedQueryResponse])
async def list_saved_queries(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> list[SavedQueryResponse]:
    svc = _build_service(db, cache)
    queries = await svc.list_saved_queries(user.id)
    return [SavedQueryResponse.model_validate(q, from_attributes=True) for q in queries]


@router.post("/saved-queries", response_model=SavedQueryResponse, status_code=201)
async def create_saved_query(
    body: SavedQueryCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SavedQueryResponse:
    svc = _build_service(db, cache)
    sq = await svc.create_saved_query(
        user.id, name=body.name, description=body.description, query_params=body.query_params
    )
    return SavedQueryResponse.model_validate(sq, from_attributes=True)


@router.delete("/saved-queries/{query_id}", status_code=204)
async def delete_saved_query(
    query_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> None:
    svc = _build_service(db, cache)
    await svc.delete_saved_query(query_id, user.id)

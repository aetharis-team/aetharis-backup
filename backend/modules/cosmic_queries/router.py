"""API router for the Cosmic Queries module."""

from __future__ import annotations

import logging
import re
import uuid  # noqa: TC003
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import SQLAlchemyError

from backend.core.deps import get_cache, get_current_user, get_db, get_language
from backend.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from backend.core.middleware import RateLimitDep
from backend.modules.cosmic_queries.factory import build_catalog_service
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
from backend.shared.llm.client import get_lms_client, get_on_client_lost

if TYPE_CHECKING:
    from collections.abc import Callable

    import lmstudio as lms
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter()

_llm_rate_limit = RateLimitDep("10/minute")


# -- Catalogs ----------------------------------------------------------------


@router.get("/catalogs", response_model=CatalogsResponse)
async def list_catalogs(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> CatalogsResponse:
    svc = build_catalog_service(db, cache)
    catalogs = await svc.list_catalogs()
    return CatalogsResponse(catalogs=catalogs)


@router.get("/resolve/{name}", response_model=ObjectResolveResponse)
async def resolve_object(
    name: str = Path(max_length=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> ObjectResolveResponse:
    svc = build_catalog_service(db, cache)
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
    on_client_lost: Callable[[], None] = Depends(get_on_client_lost),
    lang: str = Depends(get_language),
) -> InterpretQueryResponse:
    svc = build_catalog_service(db, cache, lms_client=lms_client, on_client_lost=on_client_lost)
    result = await svc.interpret_query(req.query, req.context, lang=lang)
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
    svc = build_catalog_service(db, cache)
    result = await svc.query_multi(
        catalogs=catalogs, ra=ra, dec=dec, radius=radius, limit=limit, offset=offset
    )
    count = result.get("total_fetched", 0)
    try:
        await svc.save_multi_query_history(
            user_id=user.id,
            catalogs=catalogs,
            ra=ra,
            dec=dec,
            query_params={
                "ra": ra,
                "dec": dec,
                "radius": radius,
                "limit": limit,
                "catalogs": catalogs,
            },
            result_count=count,
        )
    except (SQLAlchemyError, OSError, ConflictError) as exc:
        logger.warning(
            "Failed to save query history: user=%s catalogs=%s err=%s",
            user.id,
            catalogs,
            exc,
            exc_info=True,
        )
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
    svc = build_catalog_service(db, cache)
    result = await svc.query_catalog(
        catalog_name, ra=ra, dec=dec, radius=radius, limit=limit, offset=offset
    )
    count = result.get("total_fetched", 0)
    try:
        await svc.save_single_query_history(
            user_id=user.id,
            catalog_name=catalog_name,
            ra=ra,
            dec=dec,
            query_params={"ra": ra, "dec": dec, "radius": radius, "limit": limit},
            result_count=count,
        )
    except (SQLAlchemyError, OSError, ConflictError) as exc:
        logger.warning(
            "Failed to save query history: user=%s catalog=%s err=%s",
            user.id,
            catalog_name,
            exc,
            exc_info=True,
        )
    return QueryResponse(**result)


# -- Export ------------------------------------------------------------------


_EXPORT_FORMATS = {"votable", "csv"}


@router.get("/export/{export_format}")
async def export_catalog(
    export_format: str = Path(max_length=10),
    catalog_name: str = Query(..., max_length=50),
    ra: float = Query(..., ge=0, le=360),
    dec: float = Query(..., ge=-90, le=90),
    radius: float = Query(0.1, ge=0.001, le=5.0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> StreamingResponse:
    if export_format not in _EXPORT_FORMATS:
        raise DomainValidationError(
            f"Unsupported export format: {export_format}. Use 'votable' or 'csv'."
        )

    from backend.modules.cosmic_queries.export_builder import (
        build_annotated_csv,
        build_votable,
    )

    safe_name = re.sub(r"[^\w\-.]", "_", catalog_name)

    svc = build_catalog_service(db, cache)
    df = await svc.query_catalog_dataframe(catalog_name, ra=ra, dec=dec, radius=radius)

    if export_format == "votable":
        content = build_votable(df, catalog_name)
        return StreamingResponse(
            iter([content]),
            media_type="application/x-votable+xml",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.vot"'},
        )

    # CSV
    content_str = build_annotated_csv(df, catalog_name)
    return StreamingResponse(
        iter([content_str]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
    )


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
    include_all_columns: bool = Query(False),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> QueryResponse:
    svc = build_catalog_service(db, cache)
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
        include_all_columns=include_all_columns,
    )
    count = result.get("total_fetched", 0)
    try:
        await svc.save_crossmatch_history(
            user_id=user.id,
            ra=ra,
            dec=dec,
            query_params={
                "ra": ra,
                "dec": dec,
                "radius": radius,
                "limit": limit,
                "max_sep_arcsec": max_sep_arcsec,
            },
            result_count=count,
            max_sep_arcsec=max_sep_arcsec,
        )
    except (SQLAlchemyError, OSError, ConflictError) as exc:
        logger.warning(
            "Failed to save query history: user=%s ra=%.4f dec=%.4f err=%s",
            user.id,
            ra,
            dec,
            exc,
            exc_info=True,
        )
    return QueryResponse(**result)


# -- Anomalies ---------------------------------------------------------------


@router.post("/anomalies", response_model=AnomalyResponse)
async def detect_anomalies(
    req: AnomalyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> AnomalyResponse:
    svc = build_catalog_service(db, cache)
    result = await svc.detect_anomalies(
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
    on_client_lost: Callable[[], None] = Depends(get_on_client_lost),
    lang: str = Depends(get_language),
) -> InterpretAnomalyResponse:
    svc = build_catalog_service(db, cache, lms_client=lms_client, on_client_lost=on_client_lost)
    result = await svc.interpret_anomaly(req.anomaly, lang=lang)
    return InterpretAnomalyResponse(**result)


# -- SED (Spectral Energy Distribution) --------------------------------------


@router.post("/sed", response_model=SEDResponse)
async def build_sed(
    req: SEDRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SEDResponse:
    svc = build_catalog_service(db, cache)
    magnitudes = [m.model_dump() for m in req.magnitudes]
    result = svc.build_sed(magnitudes, teff=req.teff)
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
    on_client_lost: Callable[[], None] = Depends(get_on_client_lost),
) -> LLMStatusResponse:
    svc = build_catalog_service(db, cache, lms_client=lms_client, on_client_lost=on_client_lost)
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
    svc = build_catalog_service(db, cache)
    entries = await svc.list_history(user.id, limit=limit, offset=offset, search=search)
    return [QueryHistoryResponse.model_validate(e, from_attributes=True) for e in entries]


@router.post("/history/{entry_id}/favorite", response_model=FavoriteResponse)
async def toggle_favorite(
    entry_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, Any]:
    svc = build_catalog_service(db, cache)
    is_fav = await svc.toggle_favorite(entry_id, user.id)
    return {"is_favorite": is_fav}


@router.delete("/history/{entry_id}", status_code=204)
async def delete_history_entry(
    entry_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> None:
    svc = build_catalog_service(db, cache)
    await svc.archive_history(entry_id, user.id)


@router.patch("/history/{entry_id}", response_model=QueryHistoryResponse)
async def rename_history_entry(
    entry_id: uuid.UUID,
    body: HistoryLabelUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> QueryHistoryResponse:
    svc = build_catalog_service(db, cache)
    entry = await svc.rename_history(entry_id, user.id, body.display_label)
    return QueryHistoryResponse.model_validate(entry, from_attributes=True)


# -- Saved queries -----------------------------------------------------------


@router.get("/saved-queries", response_model=list[SavedQueryResponse])
async def list_saved_queries(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=10000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> list[SavedQueryResponse]:
    svc = build_catalog_service(db, cache)
    queries = await svc.list_saved_queries(user.id, limit=limit, offset=offset)
    return [SavedQueryResponse.model_validate(q, from_attributes=True) for q in queries]


@router.post("/saved-queries", response_model=SavedQueryResponse, status_code=201)
async def create_saved_query(
    body: SavedQueryCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SavedQueryResponse:
    svc = build_catalog_service(db, cache)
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
    svc = build_catalog_service(db, cache)
    await svc.delete_saved_query(query_id, user.id)

"""API router for the Discovery Engine module."""

from __future__ import annotations

import logging
import uuid  # noqa: TC003 -- FastAPI resolves path param types at runtime
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.exceptions import NotFoundError, ServiceUnavailableError
from backend.modules.discovery_engine.poi_service import POIService
from backend.modules.discovery_engine.rule_repository import RuleRepository
from backend.modules.discovery_engine.schemas import (
    BatchCreateResponse,
    BatchPOICreate,
    DiscoveryRuleCreate,
    DiscoveryRuleResponse,
    DiscoveryRuleUpdate,
    ExternalMatchResponse,
    InterpretResponse,
    POIListResponse,
    POIResponse,
    POIStatsResponse,
    ScanRequest,
    ScanResponse,
    StatusUpdateRequest,
    StatusUpdateResponse,
    ToggleResponse,
)
from backend.modules.discovery_engine.service import DiscoveryService
from backend.shared.data_sources.vizier import VizierSource
from backend.shared.llm.client import get_lms_client

if TYPE_CHECKING:
    import lmstudio as lms
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter()


def _build_discovery_service(
    db: AsyncSession,
    cache: RedisCache,
    lms_client: lms.AsyncClient | None = None,
) -> DiscoveryService:
    """Build a DiscoveryService with real dependencies."""
    vizier = VizierSource(cache=cache)
    try:
        from backend.core.config import get_settings
        from backend.shared.llm.client import create_llm_client

        settings = get_settings()
        llm = create_llm_client(settings, lms_client=lms_client)
    except Exception as exc:
        logger.debug("LLM client init failed: %s", exc)
        llm = None
    return DiscoveryService(db=db, cache=cache, vizier=vizier, llm=llm)


def _poi_to_response(poi: Any) -> POIResponse:
    """Convert a POI ORM object to a response schema."""
    ext_matches = []
    if hasattr(poi, "external_matches") and poi.external_matches:
        for m in poi.external_matches:
            ep = m.external_poi
            ext_matches.append(
                ExternalMatchResponse(
                    external_id=ep.external_id,
                    source=ep.source,
                    name=ep.name,
                    object_type=ep.object_type,
                    separation_arcsec=m.separation_arcsec,
                    confidence=m.confidence,
                )
            )
    return POIResponse(
        id=poi.id,
        source_id=poi.source_id,
        rule_id=poi.rule_id,
        rule_name=poi.rule_name,
        status=poi.status,
        score=poi.score,
        ra=poi.ra,
        dec=poi.dec,
        source_data=poi.source_data,
        anomalies=poi.anomalies,
        interpretation=poi.interpretation,
        notes=poi.notes,
        region=poi.region,
        created_at=poi.created_at,
        updated_at=poi.updated_at,
        external_matches=ext_matches,
    )


# -- Rules -------------------------------------------------------------------


@router.get("/rules", response_model=list[DiscoveryRuleResponse])
async def list_rules(
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0, le=10000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DiscoveryRuleResponse]:
    """List all rules (preset + custom)."""
    repo = RuleRepository(db)
    db_rules = await repo.list_rules(user_id=user.id, limit=limit, offset=offset)
    return [DiscoveryRuleResponse.model_validate(r, from_attributes=True) for r in db_rules]


@router.post("/rules", response_model=DiscoveryRuleResponse, status_code=201)
async def create_rule(
    body: DiscoveryRuleCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DiscoveryRuleResponse:
    """Create a custom discovery rule."""
    repo = RuleRepository(db)
    rule = await repo.save_rule(
        user_id=user.id,
        name=body.name,
        description=body.description,
        conditions=[c.model_dump() for c in body.conditions],
        priority=body.priority.value,
        tags=body.tags,
    )
    return DiscoveryRuleResponse.model_validate(rule, from_attributes=True)


@router.post("/rules/{rule_id}/toggle", response_model=ToggleResponse)
async def toggle_rule(
    rule_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Toggle a rule's enabled state."""
    repo = RuleRepository(db)
    rule = await repo.get_rule(rule_id)
    if not rule:
        raise NotFoundError("Rule not found")
    if rule.user_id is None and user.role != "admin":
        raise NotFoundError("Rule not found")
    if rule.user_id is not None and rule.user_id != user.id:
        raise NotFoundError("Rule not found")
    new_state = await repo.toggle_rule(rule_id)
    return {"enabled": new_state}


@router.put("/rules/{rule_id}", response_model=DiscoveryRuleResponse)
async def update_rule(
    rule_id: uuid.UUID,
    body: DiscoveryRuleUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DiscoveryRuleResponse:
    """Update a custom discovery rule (presets cannot be edited)."""
    repo = RuleRepository(db)
    rule = await repo.get_rule(rule_id)
    if not rule:
        raise NotFoundError("Rule not found")
    if rule.is_preset:
        raise HTTPException(status_code=403, detail="Preset rules cannot be edited")
    if rule.user_id != user.id:
        raise NotFoundError("Rule not found")
    updated = await repo.update_rule(
        rule_id,
        name=body.name,
        description=body.description,
        conditions=[c.model_dump() for c in body.conditions] if body.conditions else None,
        priority=body.priority.value if body.priority else None,
        enabled=body.enabled,
        tags=body.tags,
    )
    return DiscoveryRuleResponse.model_validate(updated, from_attributes=True)


@router.delete("/rules/{rule_id}", status_code=204)
async def delete_rule(
    rule_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a custom rule (presets cannot be deleted)."""
    repo = RuleRepository(db)
    rule = await repo.get_rule(rule_id)
    if not rule or rule.is_preset:
        raise NotFoundError("Rule not found or is a preset")
    if rule.user_id != user.id:
        raise NotFoundError("Rule not found or is a preset")
    await repo.delete_rule(rule_id)


# -- Scan --------------------------------------------------------------------


@router.post("/scan", response_model=ScanResponse)
async def scan_region(
    body: ScanRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> ScanResponse:
    """Scan a sky region for Points of Interest."""
    svc = _build_discovery_service(db, cache)
    try:
        result = await svc.scan_region(
            ra=body.ra,
            dec=body.dec,
            radius_deg=body.radius_deg,
            target=body.target,
            user_id=user.id,
        )
    except (NotFoundError, ServiceUnavailableError):
        raise
    except Exception as exc:
        logger.error("Scan failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=422, detail="Invalid scan data") from exc

    return ScanResponse(
        success=True,
        sources_scanned=result["sources_scanned"],
        anomalies_found=result["anomalies_found"],
        pois_found=result["pois_found"],
        pois=[_poi_to_response(p) for p in result.get("pois", [])],
    )


# -- POIs --------------------------------------------------------------------


@router.get("/pois", response_model=POIListResponse)
async def list_pois(
    status: str | None = Query(None),
    min_score: float | None = Query(None, ge=0, le=100),
    order_by: str = Query("score", pattern=r"^(score|created_at|source_id)$"),
    descending: bool = Query(True),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0, le=10000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> POIListResponse:
    """List POIs with optional filtering and sorting."""
    svc = POIService(db)
    pois = await svc.list_pois(
        user_id=user.id,
        status=status,
        min_score=min_score,
        order_by=order_by,
        descending=descending,
        limit=limit,
        offset=offset,
    )
    total = await svc.count_pois(user_id=user.id, status=status, min_score=min_score)
    return POIListResponse(
        total=total,
        pois=[_poi_to_response(p) for p in pois],
    )


@router.get("/pois/{poi_id}", response_model=POIResponse)
async def get_poi(
    poi_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> POIResponse:
    """Get a specific POI."""
    svc = POIService(db)
    poi = await svc.get_poi(poi_id)
    if not poi or poi.user_id != user.id:
        raise NotFoundError("POI not found")
    return _poi_to_response(poi)


@router.post("/pois/batch", response_model=BatchCreateResponse)
async def batch_create_pois(
    body: BatchPOICreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, Any]:
    """Batch create POIs from external source (e.g. Cosmic Queries)."""
    svc = _build_discovery_service(db, cache)
    return await svc.batch_create_pois(items=body.pois, user_id=user.id)


@router.post("/pois/{poi_id}/status", response_model=StatusUpdateResponse)
async def update_poi_status(
    poi_id: uuid.UUID,
    body: StatusUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Update a POI's status."""
    svc = POIService(db)
    poi = await svc.get_poi(poi_id)
    if not poi or poi.user_id != user.id:
        raise NotFoundError("POI not found")
    await svc.update_poi_status(poi_id, body.status.value, body.notes)
    return {"success": True}


@router.post("/pois/{poi_id}/interpret", response_model=InterpretResponse)
async def interpret_poi(
    poi_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    lms_client: lms.AsyncClient | None = Depends(get_lms_client),
) -> InterpretResponse:
    """Generate LLM interpretation for a POI."""
    svc = _build_discovery_service(db, cache, lms_client=lms_client)
    result = await svc.interpret_poi(poi_id, user.id)
    return InterpretResponse(**result)


@router.delete("/pois/{poi_id}", status_code=204)
async def delete_poi(
    poi_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a POI."""
    svc = POIService(db)
    poi = await svc.get_poi(poi_id)
    if not poi or poi.user_id != user.id:
        raise NotFoundError("POI not found")
    await svc.delete_poi(poi_id)


# -- Stats -------------------------------------------------------------------


@router.get("/stats", response_model=POIStatsResponse)
async def get_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> POIStatsResponse:
    """Get discovery statistics."""
    svc = POIService(db)
    repo = RuleRepository(db)
    stats = await svc.get_poi_stats(user.id)
    rule_stats = await repo.get_rule_stats(user.id)
    return POIStatsResponse(
        total=stats["total"],
        by_status=stats["by_status"],
        avg_score=stats["avg_score"],
        rules=rule_stats,
    )

"""API router for the Discovery Engine module."""

from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError

from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.exceptions import NotFoundError, ServiceUnavailableError
from backend.modules.discovery_engine.poi_service import POIService
from backend.modules.discovery_engine.rules_service import (
    RulesService,
    get_preset_rules,
)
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
from backend.shared.formula_provider import FormulaProvider
from backend.shared.llm.client import get_lms_client

if TYPE_CHECKING:
    import lmstudio as lms
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter()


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
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DiscoveryRuleResponse]:
    """List all rules (preset + custom)."""
    svc = POIService(db)
    db_rules = await svc.list_rules(user_id=user.id, limit=limit, offset=offset)
    return [DiscoveryRuleResponse.model_validate(r, from_attributes=True) for r in db_rules]


@router.post("/rules", response_model=DiscoveryRuleResponse, status_code=201)
async def create_rule(
    body: DiscoveryRuleCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DiscoveryRuleResponse:
    """Create a custom discovery rule."""
    svc = POIService(db)
    rule = await svc.save_rule(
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
    svc = POIService(db)
    rule = await svc.get_rule(rule_id)
    if not rule:
        raise NotFoundError("Rule not found")
    if rule.user_id is None and user.role != "admin":
        raise NotFoundError("Rule not found")
    if rule.user_id is not None and rule.user_id != user.id:
        raise NotFoundError("Rule not found")
    new_state = await svc.toggle_rule(rule_id)
    return {"enabled": new_state}


@router.put("/rules/{rule_id}", response_model=DiscoveryRuleResponse)
async def update_rule(
    rule_id: uuid.UUID,
    body: DiscoveryRuleUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DiscoveryRuleResponse:
    """Update a custom discovery rule (presets cannot be edited)."""
    svc = POIService(db)
    rule = await svc.get_rule(rule_id)
    if not rule:
        raise NotFoundError("Rule not found")
    if rule.is_preset:
        raise HTTPException(status_code=403, detail="Preset rules cannot be edited")
    if rule.user_id != user.id:
        raise NotFoundError("Rule not found")
    updated = await svc.update_rule(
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
    svc = POIService(db)
    rule = await svc.get_rule(rule_id)
    if not rule or rule.is_preset:
        raise NotFoundError("Rule not found or is a preset")
    if rule.user_id != user.id:
        raise NotFoundError("Rule not found or is a preset")
    await svc.delete_rule(rule_id)


# -- Scan --------------------------------------------------------------------


@router.post("/scan", response_model=ScanResponse)
async def scan_region(
    body: ScanRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> ScanResponse:
    """Scan a sky region for Points of Interest."""
    from backend.shared.anomaly_service import AnomalyService
    from backend.shared.data_sources.vizier import VizierSource

    vizier = VizierSource(cache=cache)

    # Resolve coordinates
    ra = body.ra
    dec = body.dec
    if body.target and (ra is None or dec is None):
        resolved = await vizier.resolve_object_name(body.target)
        if resolved is None:
            raise NotFoundError(f"Object '{body.target}' not found")
        ra = resolved["ra"]
        dec = resolved["dec"]

    if ra is None or dec is None:
        raise NotFoundError("Coordinates or target name required")

    # Query Gaia
    try:
        gaia_result = await vizier.query_catalog(
            "gaia", ra=ra, dec=dec, radius_deg=body.radius_deg, limit=500
        )
    except Exception as exc:
        logger.error("Gaia catalog query failed: %s", exc)
        raise ServiceUnavailableError("Catalog query temporarily unavailable") from exc

    raw_data = gaia_result.to_dict(orient="records") if not gaia_result.empty else []
    if not raw_data:
        return ScanResponse(success=True, sources_scanned=0, anomalies_found=0, pois_found=0)

    # Convert numpy types to native Python for JSON serialization downstream
    import math

    import numpy as np

    def _sanitize(val: Any) -> Any:
        if isinstance(val, np.integer):
            return int(val)
        if isinstance(val, np.floating):
            return None if math.isnan(val) else float(val)
        if isinstance(val, np.ndarray):
            return val.tolist()
        return val

    data = [{k: _sanitize(v) for k, v in row.items()} for row in raw_data]

    # Load formula provider
    provider = FormulaProvider(db=db)
    await provider.load("discovery_engine")

    # Detect anomalies
    anomaly_svc = AnomalyService(formulas=provider)
    try:
        anomaly_result = anomaly_svc.analyze_crossmatch_data(data)
    except Exception as exc:
        logger.warning("Anomaly detection failed, continuing without anomalies: %s", exc)
        anomaly_result = {"source_anomalies": {}, "total_anomalies": 0}
    source_anomalies = anomaly_result.get("source_anomalies", {})

    # Convert to anomalies_by_source format
    import pandas as pd

    anomalies_by_source: dict[str, list[dict[str, Any]]] = {}
    for sid, info in source_anomalies.items():
        anomalies_by_source[sid] = info.get("anomalies", [])

    # Evaluate rules
    try:
        df = pd.DataFrame(data)
        rules_svc = RulesService(formulas=provider)
        poi_results = rules_svc.evaluate_dataframe(df, anomalies_by_source)
    except Exception as exc:
        logger.error("Rule evaluation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=422, detail="Invalid scan data") from exc

    # Persist POIs
    poi_svc = POIService(db)
    created_pois = []
    for pr in poi_results:
        # Find or create rule in DB for FK reference
        try:
            db_rule = await _ensure_rule_in_db(poi_svc, pr.rule_id, pr.rule_name, user.id)
        except Exception as exc:
            logger.error("Failed to ensure rule %s in DB: %s", pr.rule_id, exc, exc_info=True)
            raise HTTPException(status_code=500, detail="Failed to persist discovery rule") from exc
        try:
            poi = await poi_svc.create_poi(
                user_id=user.id,
                source_id=pr.source_id,
                rule_id=db_rule.id,
                rule_name=pr.rule_name,
                score=pr.score,
                ra=pr.ra,
                dec=pr.dec,
                source_data=pr.source_data,
                anomalies=pr.anomalies,
                region=body.target,
            )
            created_pois.append(poi)
        except IntegrityError:
            await db.rollback()
            logger.debug("Skipping duplicate POI %s", pr.source_id)
        except Exception:
            await db.rollback()
            logger.error("Failed to create POI %s: %s", pr.source_id, pr, exc_info=True)

    return ScanResponse(
        success=True,
        sources_scanned=len(data),
        anomalies_found=anomaly_result.get("total_anomalies", 0),
        pois_found=len(created_pois),
        pois=[_poi_to_response(p) for p in created_pois],
    )


async def _ensure_rule_in_db(
    poi_svc: POIService, preset_id: str, rule_name: str, user_id: uuid.UUID
) -> Any:
    """Ensure a preset rule exists in DB. Create if needed."""
    from sqlalchemy import select

    from backend.modules.discovery_engine.models import DiscoveryRule as RuleModel

    result = await poi_svc._session.execute(
        select(RuleModel).where(RuleModel.name == rule_name).limit(1)
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing

    presets = get_preset_rules()
    preset = next((p for p in presets if p.id == preset_id), None)
    if preset is None:
        raise NotFoundError(f"Preset {preset_id} not found")
    conditions = [
        {"field": c.field, "operator": c.operator, "value": c.value} for c in preset.conditions
    ]

    try:
        return await poi_svc.save_rule(
            name=rule_name,
            conditions=conditions,
            priority=preset.priority.value,
            tags=preset.tags,
            is_preset=True,
        )
    except IntegrityError:
        await poi_svc._session.rollback()
        result = await poi_svc._session.execute(
            select(RuleModel).where(RuleModel.name == rule_name).limit(1)
        )
        return result.scalar_one()


# -- POIs --------------------------------------------------------------------


@router.get("/pois", response_model=POIListResponse)
async def list_pois(
    status: str | None = Query(None),
    min_score: float | None = Query(None, ge=0, le=100),
    order_by: str = Query("score", pattern=r"^(score|created_at|source_id)$"),
    descending: bool = Query(True),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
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
) -> dict[str, Any]:
    """Batch create POIs from external source (e.g. Cosmic Queries)."""
    svc = POIService(db)
    created = 0
    failed = 0
    for item in body.pois:
        try:
            rule_id = uuid.UUID(item.rule_id) if len(item.rule_id) > 10 else None
        except (ValueError, AttributeError):
            rule_id = None

        if rule_id is None:
            db_rule = await _ensure_rule_in_db(svc, item.rule_id, item.rule_name, user.id)
            rule_id = db_rule.id
        else:
            rule = await svc.get_rule(rule_id)
            if rule and rule.user_id is not None and rule.user_id != user.id:
                raise HTTPException(status_code=403, detail="Not allowed to use this rule")

        try:
            await svc.create_poi(
                user_id=user.id,
                source_id=item.source_id,
                rule_id=rule_id,
                rule_name=item.rule_name,
                score=item.score,
                ra=item.ra,
                dec=item.dec,
                source_data=item.source_data,
                anomalies=item.anomalies,
            )
            created += 1
        except Exception:
            await db.rollback()
            logger.error("Failed to create POI %s: %s", item.source_id, item, exc_info=True)
            failed += 1

    return {"success": True, "created": created, "failed": failed}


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
    svc = POIService(db)
    poi = await svc.get_poi(poi_id)
    if not poi or poi.user_id != user.id:
        raise NotFoundError("POI not found")

    try:
        from backend.core.config import get_settings
        from backend.shared.llm.agents import interpret_anomaly
        from backend.shared.llm.client import create_llm_client

        settings = get_settings()
        llm = create_llm_client(settings, lms_client=lms_client)
        if not llm or not llm.is_available:
            return InterpretResponse(success=False, error="LLM service unavailable")

        anomaly_data = {
            "source_id": poi.source_id,
            "rule_name": poi.rule_name,
            "score": poi.score,
            "ra": poi.ra,
            "dec": poi.dec,
            "anomalies": poi.anomalies,
            "source_data": poi.source_data,
        }
        interpretation = await interpret_anomaly(llm, anomaly_data)
        await svc.update_poi_interpretation(poi_id, interpretation)
        return InterpretResponse(success=True, interpretation=interpretation)
    except Exception as exc:
        logger.warning("Interpretation failed for POI %s: %s", poi_id, exc)
        return InterpretResponse(success=False, error="Interpretation failed")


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
    stats = await svc.get_poi_stats(user.id)
    db_rules = await svc.list_rules(user_id=user.id)
    preset_count = sum(1 for r in db_rules if r.is_preset)
    custom_count = sum(1 for r in db_rules if not r.is_preset)

    enabled_count = sum(1 for r in db_rules if r.enabled)
    return POIStatsResponse(
        total=stats["total"],
        by_status=stats["by_status"],
        avg_score=stats["avg_score"],
        rules={
            "total": preset_count + custom_count,
            "enabled": enabled_count,
            "preset_count": preset_count,
            "custom_count": custom_count,
        },
    )

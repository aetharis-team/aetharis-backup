"""API router for the Launch Risk module."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, Query

from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.exceptions import NotFoundError, ServiceUnavailableError
from backend.modules.launch_risk.config import (
    LAUNCH_SITES,
    TARGET_ORBITS,
    get_orbit_details,
    get_site_details,
)
from backend.modules.launch_risk.schemas import (
    AssessmentDetailResponse,
    AssessmentHistoryItem,
    AssessmentHistoryResponse,
    DataSourcesStatusResponse,
    LaunchSiteSchema,
    LaunchSitesResponse,
    OrbitalDataResponse,
    RiskAssessmentRequest,
    RiskAssessmentResponse,
    RiskFactorsSchema,
    SpaceTrackObjectsResponse,
    SpaceTrackStatusResponse,
    TargetOrbitSchema,
    TargetOrbitsResponse,
    TLECategoriesResponse,
    TLEDataResponse,
)
from backend.modules.launch_risk.service import RiskService
from backend.shared.data_sources.celestrak import TLE_CATEGORIES, fetch_tle
from backend.shared.data_sources.spacetrack import SpaceTrackClient
from backend.shared.formula_provider import FormulaProvider

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter()


# -- Launch sites -------------------------------------------------------------


@router.get("/sites", response_model=LaunchSitesResponse)
async def list_sites(
    user: User = Depends(get_current_user),
) -> LaunchSitesResponse:
    """List all 10 launch sites."""
    sites = [LaunchSiteSchema(name=name, **data) for name, data in LAUNCH_SITES.items()]
    return LaunchSitesResponse(sites=sites, count=len(sites))


@router.get("/sites/{name}", response_model=LaunchSiteSchema)
async def get_site(
    name: str,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Get details for a specific launch site."""
    details = get_site_details(name)
    if details is None:
        raise NotFoundError(f"Launch site '{name}' not found")
    return details


# -- Target orbits ------------------------------------------------------------


@router.get("/orbits", response_model=TargetOrbitsResponse)
async def list_orbits(
    user: User = Depends(get_current_user),
) -> TargetOrbitsResponse:
    """List all 6 target orbit regimes."""
    orbits = [TargetOrbitSchema(name=name, **data) for name, data in TARGET_ORBITS.items()]
    return TargetOrbitsResponse(orbits=orbits, count=len(orbits))


@router.get("/orbits/{name}", response_model=TargetOrbitSchema)
async def get_orbit(
    name: str,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Get details for a specific target orbit."""
    details = get_orbit_details(name)
    if details is None:
        raise NotFoundError(f"Target orbit '{name}' not found")
    return details


# -- TLE data -----------------------------------------------------------------


@router.get("/tle/categories", response_model=TLECategoriesResponse)
async def tle_categories(
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """List available TLE categories from Celestrak."""
    return {"categories": TLE_CATEGORIES}


@router.get("/tle/{category}", response_model=TLEDataResponse)
async def tle_by_category(
    category: str,
    limit: int = Query(100, ge=1, le=500),
    user: User = Depends(get_current_user),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, Any]:
    """Fetch TLE satellite data for a category."""
    if category not in TLE_CATEGORIES:
        raise NotFoundError(f"TLE category '{category}' not found")

    try:
        satellites = await fetch_tle(cache, category=category, limit=limit)
        return {
            "category": category,
            "count": len(satellites),
            "satellites": [s.to_dict() for s in satellites],
        }
    except Exception as exc:
        logger.error("Failed to fetch TLE data for %s: %s", category, exc)
        raise ServiceUnavailableError("TLE data temporarily unavailable") from exc


# -- SpaceTrack ---------------------------------------------------------------


@router.get("/spacetrack/status", response_model=SpaceTrackStatusResponse)
async def spacetrack_status(
    user: User = Depends(get_current_user),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, Any]:
    """Check SpaceTrack API availability."""
    client = SpaceTrackClient(cache=cache)
    return RiskService.get_spacetrack_status(client)


@router.get("/spacetrack/objects", response_model=SpaceTrackObjectsResponse)
async def spacetrack_objects(
    limit: int = Query(200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, Any]:
    """Fetch tracked objects from SpaceTrack."""
    client = SpaceTrackClient(cache=cache)
    if not client.is_configured():
        raise ServiceUnavailableError("SpaceTrack API not configured")

    try:
        return await RiskService.get_spacetrack_objects(client, limit=limit)
    except Exception as exc:
        logger.error("Failed to fetch SpaceTrack objects: %s", exc)
        raise ServiceUnavailableError("SpaceTrack service unavailable") from exc


# -- Combined orbital data ----------------------------------------------------


@router.get("/orbital-data", response_model=OrbitalDataResponse)
async def orbital_data(
    orbit_name: str | None = Query(None),
    alt_min: float | None = Query(None),
    alt_max: float | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> OrbitalDataResponse:
    """Fetch and filter orbital objects by orbit name or altitude range."""
    if orbit_name:
        details = get_orbit_details(orbit_name)
        if details is None:
            raise NotFoundError(f"Unknown orbit: {orbit_name}")
        min_alt = details["alt_min"] - 100
        max_alt = details["alt_max"] + 100
    elif alt_min is not None and alt_max is not None:
        min_alt, max_alt = alt_min, alt_max
    else:
        min_alt, max_alt = 200, 2000

    svc = RiskService(db=db, cache=cache)
    filtered = await svc.filter_orbital_objects(alt_min=min_alt, alt_max=max_alt, limit=limit)

    if not filtered:
        return OrbitalDataResponse(success=False, objects=[], filtered_count=0, by_type={})

    by_type: dict[str, int] = {}
    for obj in filtered:
        obj_type = obj.get("object_type", "PAYLOAD")
        by_type[obj_type] = by_type.get(obj_type, 0) + 1

    return OrbitalDataResponse(
        success=True,
        objects=filtered,
        filtered_count=len(filtered),
        by_type=by_type,
    )


@router.get("/data-sources/status", response_model=DataSourcesStatusResponse)
async def data_sources_status(
    user: User = Depends(get_current_user),
    cache: RedisCache = Depends(get_cache),
) -> DataSourcesStatusResponse:
    """Status of all data sources."""
    celestrak_info: dict[str, Any] = {
        "available": True,
        "categories": len(TLE_CATEGORIES),
    }

    try:
        st_client = SpaceTrackClient(cache=cache)
        spacetrack_info: dict[str, Any] = {"available": st_client.is_configured()}
    except Exception:
        spacetrack_info = {"available": False}

    return DataSourcesStatusResponse(
        celestrak=celestrak_info,
        spacetrack=spacetrack_info,
    )


# -- Assessment history -------------------------------------------------------


@router.get("/assessments", response_model=AssessmentHistoryResponse)
async def list_assessments(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=10000),
) -> AssessmentHistoryResponse:
    """List past risk assessments for the current user."""
    svc = RiskService(db=db, cache=cache)
    items, total = await svc.list_assessments(user.id, limit=limit, offset=offset)
    return AssessmentHistoryResponse(
        items=[AssessmentHistoryItem(**i) for i in items],
        total=total,
    )


@router.get("/assessments/{assessment_id}", response_model=AssessmentDetailResponse)
async def get_assessment(
    assessment_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> AssessmentDetailResponse:
    """Get a specific past assessment by ID."""
    svc = RiskService(db=db, cache=cache)
    result = await svc.get_assessment(assessment_id, user.id)
    return AssessmentDetailResponse(**result)


@router.delete("/assessments/{assessment_id}", status_code=204)
async def delete_assessment(
    assessment_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> None:
    """Delete a past assessment."""
    svc = RiskService(db=db, cache=cache)
    await svc.delete_assessment(assessment_id, user.id)


# -- Risk assessment ----------------------------------------------------------


@router.post("/assess", response_model=RiskAssessmentResponse)
async def assess_risk(
    body: RiskAssessmentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> RiskAssessmentResponse:
    """Perform comprehensive launch risk assessment (PREMIUM)."""
    site_details = get_site_details(body.launch_site)
    if site_details is None:
        raise NotFoundError(f"Unknown launch site: {body.launch_site}")

    if body.target_orbit == "custom":
        if body.custom_altitude_km is None or body.custom_inclination_deg is None:
            raise NotFoundError(
                "Custom orbit requires custom_altitude_km and custom_inclination_deg"
            )
        alt = body.custom_altitude_km
        orbit_details: dict[str, Any] = {
            "name": "custom",
            "alt_min": alt - 50,
            "alt_max": alt + 50,
            "typical_inc": body.custom_inclination_deg,
            "description": f"Custom orbit at {alt:.0f} km, {body.custom_inclination_deg:.1f} deg",
            "use_cases": [],
        }
    else:
        orbit_details = get_orbit_details(body.target_orbit)  # type: ignore[assignment]  # get_orbit_details return type is broader than OrbitDetails assignment target
        if orbit_details is None:
            raise NotFoundError(f"Unknown target orbit: {body.target_orbit}")

    if body.launch_datetime:
        try:
            launch_dt = datetime.fromisoformat(body.launch_datetime.replace("Z", "+00:00"))
        except ValueError as exc:
            raise NotFoundError(f"Invalid datetime format: {exc}") from exc
    else:
        launch_dt = datetime.now(UTC)

    provider = FormulaProvider(db=db)
    await provider.load("launch_risk")

    svc = RiskService(db=db, cache=cache, formulas=provider)
    space_objects, data_warnings = await svc.fetch_and_filter_orbital_data(orbit_details, launch_dt)

    result = RiskService.assess_launch_risk(
        site_details, orbit_details, launch_dt, space_objects, formulas=provider
    )

    try:
        await svc.save_assessment(
            result=result,
            user_id=user.id,
            launch_site=body.launch_site,
            target_orbit=body.target_orbit,
            launch_datetime=body.launch_datetime,
        )
    except Exception:
        logger.warning("Failed to persist risk assessment (result still returned)")

    rf = result["risk_factors"]
    return RiskAssessmentResponse(
        overall_score=result["overall_risk_score"],
        risk_level=result["risk_level"],
        success_probability=result["success_probability"],
        collision_probability=result["collision_probability"],
        conjunction_events=result["conjunction_events"],
        risk_factors=RiskFactorsSchema(**rf),
        high_risk_objects=result["high_risk_objects"],
        recommendations=result["recommendations"],
        optimal_windows=result["optimal_windows"],
        density_analysis=result["density_analysis"],
        data_warnings=data_warnings,
    )

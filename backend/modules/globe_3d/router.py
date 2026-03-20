"""API router for the Globe 3D module."""

from __future__ import annotations

import logging
import uuid  # noqa: TC003
from typing import TYPE_CHECKING, Literal

from fastapi import APIRouter, Depends, Query

from backend.core.deps import get_cache, get_current_user, get_db
from backend.modules.globe_3d.schemas import (
    CZMLGenerateRequest,
    CZMLResponse,
    GroundTrackResponse,
    OrbitalInfoResponse,
    SavedViewCreate,
    SavedViewResponse,
    SavedViewUpdate,
    TrackedObjectCreate,
    TrackedObjectResponse,
    TrackedObjectUpdate,
    VisibilityParams,
    VisibilityResponse,
)
from backend.modules.globe_3d.service import Globe3DService

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

router = APIRouter()


def _build_service(db: AsyncSession, cache: RedisCache) -> Globe3DService:
    """Build a Globe3DService with real dependencies."""
    return Globe3DService(db=db, cache=cache)


# -- CZML / Orbital ----------------------------------------------------------


@router.post("/czml", response_model=CZMLResponse)
async def generate_czml(
    body: CZMLGenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> CZMLResponse:
    """Generate CZML data for Cesium 3D visualization."""
    svc = _build_service(db, cache)
    return await svc.generate_czml(
        norad_ids=body.norad_ids,
        category=body.category,
        propagation_minutes=body.propagation_minutes,
        step_seconds=body.step_seconds,
        max_objects=body.max_objects,
        altitude_min=body.altitude_min,
        altitude_max=body.altitude_max,
        object_type=body.object_type,
        source=body.source,
    )


@router.get("/ground-track/{norad_id}", response_model=GroundTrackResponse)
async def get_ground_track(
    norad_id: int,
    duration_minutes: int = Query(90, ge=1, le=1440),
    step_seconds: int = Query(60, ge=1, le=3600),
    source: Literal["celestrak", "spacetrack", "combined"] = Query("celestrak"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> GroundTrackResponse:
    """Get ground track for a satellite."""
    svc = _build_service(db, cache)
    return await svc.get_ground_track(norad_id, duration_minutes, step_seconds, source=source)


@router.post("/visibility", response_model=VisibilityResponse)
async def check_visibility(
    body: VisibilityParams,
    norad_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> VisibilityResponse:
    """Check satellite visibility from an observer location."""
    svc = _build_service(db, cache)
    return await svc.check_satellite_visibility(
        norad_id,
        body.observer_lat,
        body.observer_lon,
        body.observer_alt,
        source=body.source,
    )


@router.get("/orbital-info/{norad_id}", response_model=OrbitalInfoResponse)
async def get_orbital_info(
    norad_id: int,
    source: Literal["celestrak", "spacetrack", "combined"] = Query("celestrak"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> OrbitalInfoResponse:
    """Get orbital parameters for a satellite."""
    svc = _build_service(db, cache)
    return await svc.get_orbital_info(norad_id, source=source)


# -- Saved views --------------------------------------------------------------


@router.get("/views", response_model=list[SavedViewResponse])
async def list_views(
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0, le=10000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> list[SavedViewResponse]:
    """List all saved views for the current user."""
    svc = _build_service(db, cache)
    views = await svc.list_views(user.id, limit=limit, offset=offset)
    return [SavedViewResponse.model_validate(v, from_attributes=True) for v in views]


@router.post("/views", response_model=SavedViewResponse, status_code=201)
async def create_view(
    body: SavedViewCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SavedViewResponse:
    """Create a saved globe view."""
    svc = _build_service(db, cache)
    view = await svc.create_view(user.id, body)
    return SavedViewResponse.model_validate(view, from_attributes=True)


@router.get("/views/{view_id}", response_model=SavedViewResponse)
async def get_view(
    view_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SavedViewResponse:
    """Get a specific saved view."""
    svc = _build_service(db, cache)
    view = await svc.get_view(user.id, view_id)
    return SavedViewResponse.model_validate(view, from_attributes=True)


@router.put("/views/{view_id}", response_model=SavedViewResponse)
async def update_view(
    view_id: uuid.UUID,
    body: SavedViewUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SavedViewResponse:
    """Update a saved view."""
    svc = _build_service(db, cache)
    view = await svc.update_view(user.id, view_id, body)
    return SavedViewResponse.model_validate(view, from_attributes=True)


@router.delete("/views/{view_id}", status_code=204)
async def delete_view(
    view_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> None:
    """Delete a saved view."""
    svc = _build_service(db, cache)
    await svc.delete_view(user.id, view_id)


# -- Tracked objects ----------------------------------------------------------


@router.get("/tracked", response_model=list[TrackedObjectResponse])
async def list_tracked(
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0, le=10000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> list[TrackedObjectResponse]:
    """List all tracked objects for the current user."""
    svc = _build_service(db, cache)
    tracked = await svc.list_tracked(user.id, limit=limit, offset=offset)
    return [TrackedObjectResponse.model_validate(t, from_attributes=True) for t in tracked]


@router.post("/tracked", response_model=TrackedObjectResponse, status_code=201)
async def track_object(
    body: TrackedObjectCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> TrackedObjectResponse:
    """Start tracking a satellite."""
    svc = _build_service(db, cache)
    obj = await svc.track_object(user.id, body)
    return TrackedObjectResponse.model_validate(obj, from_attributes=True)


@router.put("/tracked/{tracked_id}", response_model=TrackedObjectResponse)
async def update_tracked(
    tracked_id: uuid.UUID,
    body: TrackedObjectUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> TrackedObjectResponse:
    """Update a tracked object."""
    svc = _build_service(db, cache)
    obj = await svc.update_tracked(user.id, tracked_id, body)
    return TrackedObjectResponse.model_validate(obj, from_attributes=True)


@router.delete("/tracked/{tracked_id}", status_code=204)
async def untrack_object(
    tracked_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> None:
    """Stop tracking a satellite."""
    svc = _build_service(db, cache)
    await svc.untrack_object(user.id, tracked_id)


@router.post("/tracked/czml", response_model=CZMLResponse)
async def tracked_czml(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> CZMLResponse:
    """Generate CZML for all tracked objects."""
    svc = _build_service(db, cache)
    return await svc.get_tracked_czml(user.id)

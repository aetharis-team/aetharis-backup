"""Admin endpoints: user management, usage statistics, pipeline, health, cache."""

from __future__ import annotations

import logging
import uuid  # noqa: TC003 - needed at runtime by FastAPI/Pydantic
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: TC002 - needed at runtime by FastAPI

from backend.api.v1.admin_schemas import (
    CacheStatsResponse,
    DataSourceHealthResponse,
    PipelineHistoryResponse,
    PipelineJobStatusResponse,
    PipelineRunResponse,
)
from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.models import User, UserRole
from backend.core.pipeline_models import PipelineRun
from backend.core.quotas import TIER_QUOTAS
from backend.core.schemas import UserResponse
from backend.core.usage import UsageTracker
from backend.shared.data_sources.health import DataSourceHealthChecker

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

router = APIRouter(prefix="/admin", tags=["admin"])


class RoleUpdateRequest(BaseModel):
    role: str


class MessageResponse(BaseModel):
    message: str


class UserListResponse(BaseModel):
    users: list[UserResponse]
    total: int


class ModuleUsageResponse(BaseModel):
    modules: dict[str, dict[str, int]]


def _require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Dependency: require ADMIN role."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


@router.get("/users", response_model=UserListResponse)
async def list_users(
    role: UserRole | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=10000),
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> UserListResponse:
    """List users with optional role filter and pagination."""
    query = select(User)
    count_query = select(func.count()).select_from(User)

    if role is not None:
        query = query.where(User.role == role)
        count_query = count_query.where(User.role == role)

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    query = query.offset(offset).limit(limit)
    result = await db.execute(query)
    users = result.scalars().all()

    return UserListResponse(
        users=[UserResponse.model_validate(u, from_attributes=True) for u in users],
        total=total,
    )


@router.patch("/users/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: uuid.UUID,
    body: RoleUpdateRequest,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update a user's role (ADMIN only)."""
    if body.role not in [r.value for r in UserRole]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid role: {body.role}",
        )

    # Cannot demote self
    if admin.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot change your own role",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    old_role = user.role
    user.role = body.role
    await db.commit()
    await db.refresh(user)

    logger.info(
        "AUDIT: action=role_change admin=%s target=%s old=%s new=%s",
        admin.email,
        user_id,
        old_role,
        body.role,
    )

    return UserResponse.model_validate(user, from_attributes=True)


@router.get("/usage/{user_id}", response_model=ModuleUsageResponse)
async def get_user_usage(
    user_id: uuid.UUID,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> ModuleUsageResponse:
    """Get usage statistics for a user across all modules."""
    from backend.core.exceptions import NotFoundError

    result = await db.execute(select(User).where(User.id == user_id))
    if result.scalar_one_or_none() is None:
        raise NotFoundError(f"User {user_id} not found")

    tracker = UsageTracker(cache._redis)
    modules: dict[str, dict[str, int]] = {}

    all_modules = list(TIER_QUOTAS.get("admin", {}).keys())
    for module_name in all_modules:
        usage = await tracker.get_usage(str(user_id), module_name)
        modules[module_name] = usage

    return ModuleUsageResponse(modules=modules)


# -- Pipeline ------------------------------------------------------------------


@router.get("/pipeline/status", response_model=list[PipelineJobStatusResponse])
async def get_pipeline_status(
    request: Request,
    admin: User = Depends(_require_admin),
) -> list[PipelineJobStatusResponse]:
    """List scheduled pipeline jobs with next run time."""
    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler is None:
        return []
    return [PipelineJobStatusResponse(**info) for info in scheduler.get_jobs_info()]


@router.get("/pipeline/history", response_model=PipelineHistoryResponse)
async def get_pipeline_history(
    source: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=10000),
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> PipelineHistoryResponse:
    """Get paginated pipeline run history, optionally filtered by source."""
    query = select(PipelineRun)
    count_query = select(func.count()).select_from(PipelineRun)

    if source is not None:
        query = query.where(PipelineRun.source == source)
        count_query = count_query.where(PipelineRun.source == source)

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    query = query.order_by(desc(PipelineRun.started_at)).offset(offset).limit(limit)
    result = await db.execute(query)
    runs = result.scalars().all()

    return PipelineHistoryResponse(
        runs=[PipelineRunResponse.model_validate(r, from_attributes=True) for r in runs],
        total=total,
    )


@router.post("/pipeline/trigger/{job_id}", response_model=PipelineRunResponse)
async def trigger_pipeline(
    request: Request,
    job_id: str = Path(max_length=50, pattern=r"^[a-z_]+$"),
    admin: User = Depends(_require_admin),
) -> PipelineRunResponse:
    """Manually trigger a pipeline job."""
    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheduler not running",
        )
    try:
        run = await scheduler.run_job_now(job_id, triggered_by=f"admin:{admin.email}")
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline job not found",
        ) from None
    return PipelineRunResponse.model_validate(run, from_attributes=True)


# -- Health --------------------------------------------------------------------


@router.get("/health/sources", response_model=list[DataSourceHealthResponse])
async def get_source_health(
    admin: User = Depends(_require_admin),
    cache: RedisCache = Depends(get_cache),
) -> list[DataSourceHealthResponse]:
    """Check health of all external data sources."""
    checker = DataSourceHealthChecker(cache=cache)
    statuses = await checker.check_all()
    return [
        DataSourceHealthResponse(
            source=s.source,
            healthy=s.healthy,
            latency_ms=s.latency_ms,
            last_checked=s.last_checked,
            error=s.error,
        )
        for s in statuses
    ]


# -- Cache ---------------------------------------------------------------------


@router.get("/cache/stats", response_model=CacheStatsResponse)
async def get_cache_stats(
    admin: User = Depends(_require_admin),
    cache: RedisCache = Depends(get_cache),
) -> CacheStatsResponse:
    """Get cache hit/miss/set statistics."""
    stats = cache.stats()
    key_count = 0
    async for _ in cache._redis.scan_iter(match=f"{cache._prefix}:*"):
        key_count += 1
    return CacheStatsResponse(**stats, key_count=key_count)


_VALID_CACHE_SOURCES = frozenset({"celestrak", "spacetrack", "vizier", "simbad", "vsx", "health"})


@router.post("/cache/clear/{source}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cache(
    source: str,
    admin: User = Depends(_require_admin),
    cache: RedisCache = Depends(get_cache),
) -> None:
    """Purge all cached entries for a given source."""
    if source not in _VALID_CACHE_SOURCES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid cache source. Valid: {', '.join(sorted(_VALID_CACHE_SOURCES))}",
        )
    await cache.delete_pattern(source, "*")
    logger.info("AUDIT: action=cache_clear admin=%s source=%s", admin.email, source)


# -- RGPD Admin ----------------------------------------------------------------


class PendingDeletionsResponse(BaseModel):
    users: list[UserResponse]


@router.get("/gdpr/pending-deletions", response_model=PendingDeletionsResponse)
async def pending_deletions(
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> PendingDeletionsResponse:
    """List users with pending deletion requests."""
    result = await db.execute(select(User).where(User.deletion_requested_at.isnot(None)))
    users = result.scalars().all()
    return PendingDeletionsResponse(
        users=[UserResponse.model_validate(u, from_attributes=True) for u in users],
    )


@router.post("/gdpr/purge/{user_id}", response_model=MessageResponse)
async def admin_purge_user(
    user_id: uuid.UUID,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> dict[str, str]:
    """Admin force-purge a user immediately."""
    from backend.core.gdpr_service import GDPRService

    gdpr = GDPRService()
    try:
        await gdpr.purge_user(user_id, db, redis=cache._redis)
    except ValueError as exc:
        if "cancelled" in str(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User has no active deletion request",
            ) from None
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        ) from None
    logger.info("AUDIT: action=user_purge admin=%s target=%s", admin.email, user_id)
    return {"message": f"User {user_id} purged"}

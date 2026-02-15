"""Admin endpoints: user management and usage statistics."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.models import User, UserRole
from backend.core.quotas import TIER_QUOTAS
from backend.core.schemas import UserResponse
from backend.core.usage import UsageTracker

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

router = APIRouter(prefix="/admin", tags=["admin"])


class RoleUpdateRequest(BaseModel):
    role: str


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
    role: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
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
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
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

    user.role = body.role
    await db.commit()
    await db.refresh(user)

    return UserResponse.model_validate(user, from_attributes=True)


@router.get("/usage/{user_id}", response_model=ModuleUsageResponse)
async def get_user_usage(
    user_id: uuid.UUID,
    admin: User = Depends(_require_admin),
    cache: RedisCache = Depends(get_cache),
) -> ModuleUsageResponse:
    """Get usage statistics for a user across all modules."""
    tracker = UsageTracker(cache._redis)
    modules: dict[str, dict[str, int]] = {}

    all_modules = list(TIER_QUOTAS.get("admin", {}).keys())
    for module_name in all_modules:
        usage = await tracker.get_usage(str(user_id), module_name)
        modules[module_name] = usage

    return ModuleUsageResponse(modules=modules)

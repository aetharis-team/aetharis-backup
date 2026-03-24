"""Thin API router for shared formulas -- delegates all logic to FormulaService."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, Path, Query

from backend.core.deps import get_current_user, get_db, require_role
from backend.core.models import UserRole
from backend.modules.formulas.schemas import (
    FormulaListResponse,
    FormulaPreviewRequest,
    FormulaPreviewResponse,
    FormulaResponse,
    FormulaRevertRequest,
    FormulaUpdateRequest,
    FormulaVersionListResponse,
    FormulaVersionResponse,
    UserFormulaOverrideResponse,
    UserFormulaOverrideUpdate,
)
from backend.modules.formulas.service import FormulaService

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User

router = APIRouter(prefix="/formulas", tags=["formulas"])


# -- List ---------------------------------------------------------------------


@router.get("", response_model=FormulaListResponse)
async def list_formulas(
    module: str | None = Query(None),
    category: str | None = Query(None),
    offset: int = Query(0, ge=0, le=10000),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FormulaListResponse:
    """List formulas with optional filters."""
    svc = FormulaService(db)
    formulas, total = await svc.list_formulas(module, category, offset, limit)
    return FormulaListResponse(
        formulas=[FormulaResponse.model_validate(f) for f in formulas],
        total=total,
        offset=offset,
        limit=limit,
    )


# -- Sub-resource routes (must be BEFORE the catch-all GET) -------------------


@router.get("/by-key/{formula_key}/versions", response_model=FormulaVersionListResponse)
async def list_versions(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FormulaVersionListResponse:
    """List version history for a formula."""
    svc = FormulaService(db)
    formula, versions = await svc.list_versions(formula_key)
    return FormulaVersionListResponse(
        versions=[FormulaVersionResponse.model_validate(v) for v in versions],
        current_version=formula.version,
    )


@router.post("/by-key/{formula_key}/preview", response_model=FormulaPreviewResponse)
async def preview_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    body: FormulaPreviewRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FormulaPreviewResponse:
    """Evaluate a formula with given variables (optionally override expression)."""
    svc = FormulaService(db)
    result, expression, variables = await svc.preview_formula(
        formula_key, body.variables, body.expression_override, user.role
    )
    return FormulaPreviewResponse(
        result=result,
        expression=expression,
        variables=variables,
    )


@router.post("/by-key/{formula_key}/revert", response_model=FormulaResponse)
async def revert_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    body: FormulaRevertRequest,
    user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> FormulaResponse:
    """Revert a formula to a specific version (admin only)."""
    svc = FormulaService(db)
    formula = await svc.revert_formula(formula_key, body.target_version, user.id)
    return FormulaResponse.model_validate(formula)


@router.patch("/by-key/{formula_key}", response_model=FormulaResponse)
async def update_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    body: FormulaUpdateRequest,
    user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> FormulaResponse:
    """Update a formula (admin only). Validates expression before saving."""
    svc = FormulaService(db)
    formula = await svc.update_formula(formula_key, body, user.id)
    return FormulaResponse.model_validate(formula)


# -- User overrides -----------------------------------------------------------


@router.get("/my-overrides", response_model=list[UserFormulaOverrideResponse])
async def list_my_overrides(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[UserFormulaOverrideResponse]:
    """List all formula overrides for the current user."""
    svc = FormulaService(db)
    overrides = await svc.list_user_overrides(user.id)
    return [UserFormulaOverrideResponse.model_validate(o) for o in overrides]


@router.get("/by-key/{formula_key}/my-override", response_model=UserFormulaOverrideResponse)
async def get_my_override(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserFormulaOverrideResponse:
    """Get the current user's override for a specific formula."""
    svc = FormulaService(db)
    override = await svc.get_user_override(user.id, formula_key)
    return UserFormulaOverrideResponse.model_validate(override)


@router.put("/by-key/{formula_key}/my-override", response_model=UserFormulaOverrideResponse)
async def upsert_my_override(
    formula_key: Annotated[str, Path(max_length=150)],
    body: UserFormulaOverrideUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserFormulaOverrideResponse:
    """Create or update the current user's override for a formula."""
    svc = FormulaService(db)
    override = await svc.upsert_user_override(user.id, formula_key, body.parameters)
    return UserFormulaOverrideResponse.model_validate(override)


@router.delete("/by-key/{formula_key}/my-override", status_code=204)
async def delete_my_override(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete the current user's override for a formula (revert to global)."""
    svc = FormulaService(db)
    await svc.delete_user_override(user.id, formula_key)


# -- Get by key (catch-all, must be LAST) -------------------------------------


@router.get("/by-key/{formula_key}", response_model=FormulaResponse)
async def get_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FormulaResponse:
    """Get a formula by key."""
    svc = FormulaService(db)
    formula = await svc.get_formula(formula_key)
    return FormulaResponse.model_validate(formula)

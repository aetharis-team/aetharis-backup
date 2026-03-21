"""API router for shared formulas (CRUD + preview + versioning)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from backend.api.v1.formula_schemas import (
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
from backend.core.deps import get_current_user, get_db, require_role
from backend.core.models import User, UserRole
from backend.shared.formula_engine import FormulaEngine
from backend.shared.formula_repository import FormulaRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.formula_models import Formula

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/formulas", tags=["formulas"])


# -- Helpers ------------------------------------------------------------------


async def _get_formula_or_404(key: str, db: AsyncSession) -> tuple[Formula, FormulaRepository]:
    repo = FormulaRepository(db)
    formula = await repo.get_by_key(key)
    if formula is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Formula not found")
    return formula, repo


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
    repo = FormulaRepository(db)
    formulas, total = await repo.list_all(
        module=module, category=category, offset=offset, limit=limit
    )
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
    formula, repo = await _get_formula_or_404(formula_key, db)
    versions = await repo.get_versions(formula.id)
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
    formula, _repo = await _get_formula_or_404(formula_key, db)

    if body.expression_override and user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="expression_override requires admin role",
        )
    expression = body.expression_override or formula.expression
    engine = FormulaEngine()

    try:
        result = engine.evaluate(expression, body.variables)
    except Exception as exc:
        logger.warning("Formula evaluation error for %s: %s", formula_key, exc)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Formula evaluation failed",
        ) from exc

    return FormulaPreviewResponse(
        result=result,
        expression=expression,
        variables=body.variables,
    )


@router.post("/by-key/{formula_key}/revert", response_model=FormulaResponse)
async def revert_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    body: FormulaRevertRequest,
    user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> FormulaResponse:
    """Revert a formula to a specific version (admin only)."""
    formula, repo = await _get_formula_or_404(formula_key, db)

    try:
        await repo.revert_to_version(formula, body.target_version, changed_by=user.id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Target version not found"
        ) from exc

    await db.commit()
    await db.refresh(formula)
    return FormulaResponse.model_validate(formula)


@router.put("/by-key/{formula_key}", response_model=FormulaResponse)
async def update_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    body: FormulaUpdateRequest,
    user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> FormulaResponse:
    """Update a formula (admin only). Validates expression before saving."""
    formula, repo = await _get_formula_or_404(formula_key, db)

    if body.expression is not None:
        engine = FormulaEngine()
        errors = engine.validate_expression(body.expression)
        if errors:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid expression: {'; '.join(errors)}",
            )

    update_kwargs: dict[str, Any] = {}
    for field_name in (
        "expression",
        "parameters",
        "latex",
        "name",
        "description",
        "category",
        "validity_range_min",
        "validity_range_max",
        "source",
    ):
        val = getattr(body, field_name)
        if val is not None:
            update_kwargs[field_name] = val

    update_kwargs["change_summary"] = body.change_summary
    update_kwargs["changed_by"] = user.id

    await repo.update_formula(formula, **update_kwargs)
    await db.commit()
    await db.refresh(formula)
    return FormulaResponse.model_validate(formula)


# -- User overrides -----------------------------------------------------------


@router.get("/my-overrides", response_model=list[UserFormulaOverrideResponse])
async def list_my_overrides(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[UserFormulaOverrideResponse]:
    """List all formula overrides for the current user."""
    repo = FormulaRepository(db)
    overrides = await repo.get_user_overrides(user.id)
    return [UserFormulaOverrideResponse.model_validate(o) for o in overrides]


@router.get("/by-key/{formula_key}/my-override", response_model=UserFormulaOverrideResponse)
async def get_my_override(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserFormulaOverrideResponse:
    """Get the current user's override for a specific formula."""
    repo = FormulaRepository(db)
    override = await repo.get_user_override(user.id, formula_key)
    if override is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No override found")
    return UserFormulaOverrideResponse.model_validate(override)


@router.put("/by-key/{formula_key}/my-override", response_model=UserFormulaOverrideResponse)
async def upsert_my_override(
    formula_key: Annotated[str, Path(max_length=150)],
    body: UserFormulaOverrideUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserFormulaOverrideResponse:
    """Create or update the current user's override for a formula."""
    repo = FormulaRepository(db)
    override = await repo.upsert_user_override(user.id, formula_key, body.parameters)
    await db.commit()
    await db.refresh(override)
    return UserFormulaOverrideResponse.model_validate(override)


@router.delete("/by-key/{formula_key}/my-override", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_override(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete the current user's override for a formula (revert to global)."""
    repo = FormulaRepository(db)
    deleted = await repo.delete_user_override(user.id, formula_key)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No override found")
    await db.commit()


# -- Get by key (catch-all, must be LAST) -------------------------------------


@router.get("/by-key/{formula_key}", response_model=FormulaResponse)
async def get_formula(
    formula_key: Annotated[str, Path(max_length=150)],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FormulaResponse:
    """Get a formula by key."""
    formula, _repo = await _get_formula_or_404(formula_key, db)
    return FormulaResponse.model_validate(formula)

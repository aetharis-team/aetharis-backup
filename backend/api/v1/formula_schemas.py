"""Pydantic schemas for the formulas API."""

from __future__ import annotations

import uuid  # noqa: TC003 -- Pydantic needs at runtime
from datetime import datetime  # noqa: TC003
from typing import Any

from pydantic import BaseModel

# -- Response schemas --------------------------------------------------------


class FormulaResponse(BaseModel):
    """Full formula representation."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    key: str
    name: str
    description: str
    expression: str
    parameters: dict[str, Any]
    latex: str
    category: str
    validity_range_min: float | None
    validity_range_max: float | None
    source: str
    module: str
    is_system: bool
    version: int
    created_at: datetime
    updated_at: datetime | None


class FormulaListResponse(BaseModel):
    """Paginated formula list."""

    formulas: list[FormulaResponse]
    total: int
    offset: int
    limit: int


# -- Request schemas ---------------------------------------------------------


class FormulaUpdateRequest(BaseModel):
    """Partial update for a formula (all fields optional)."""

    expression: str | None = None
    parameters: dict[str, Any] | None = None
    latex: str | None = None
    name: str | None = None
    description: str | None = None
    category: str | None = None
    validity_range_min: float | None = None
    validity_range_max: float | None = None
    source: str | None = None
    change_summary: str = ""


class FormulaPreviewRequest(BaseModel):
    """Preview evaluation with custom variables."""

    variables: dict[str, float | int]
    expression_override: str | None = None


class FormulaRevertRequest(BaseModel):
    """Revert to a specific version."""

    target_version: int


# -- Preview response --------------------------------------------------------


class FormulaPreviewResponse(BaseModel):
    """Result of formula preview evaluation."""

    result: float | Any
    expression: str
    variables: dict[str, Any]


# -- Version schemas ---------------------------------------------------------


class FormulaVersionResponse(BaseModel):
    """A single version snapshot.

    Note: ``changed_by`` intentionally excluded to avoid leaking admin
    UUIDs to non-admin callers (F-396).
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    formula_id: uuid.UUID
    version: int
    expression: str
    parameters: dict[str, Any]
    latex: str
    change_summary: str
    created_at: datetime


class FormulaVersionListResponse(BaseModel):
    """Version history for a formula."""

    versions: list[FormulaVersionResponse]
    current_version: int


# -- User override schemas ---------------------------------------------------


class UserFormulaOverrideResponse(BaseModel):
    """User-specific parameter override."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: (
        uuid.UUID
    )  # redundant (caller knows own ID via /auth/me) but kept for API stability (F-397)
    formula_key: str
    parameters: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class UserFormulaOverrideUpdate(BaseModel):
    """Create or update a user override."""

    parameters: dict[str, Any]

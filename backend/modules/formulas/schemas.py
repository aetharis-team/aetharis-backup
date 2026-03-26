"""Pydantic schemas for the formulas API."""

from __future__ import annotations

import uuid  # noqa: TC003 -- Pydantic needs at runtime
from datetime import datetime  # noqa: TC003
from typing import Any

from pydantic import BaseModel, Field

# -- Response schemas --------------------------------------------------------


class FormulaResponse(BaseModel):
    """Full formula representation."""

    model_config = {"from_attributes": True}

    id: uuid.UUID = Field(description="Unique formula identifier")
    key: str = Field(
        description="Machine-readable slug used to reference the formula in code (e.g. 'launch_risk_score')"
    )
    name: str = Field(description="Human-readable display name for the formula")
    description: str = Field(
        description="Scientific description of what the formula computes and when to use it"
    )
    expression: str = Field(
        description="Mathematical expression in the formula DSL evaluated at runtime"
    )
    parameters: dict[str, Any] = Field(
        description="Named parameter definitions with default values and metadata (keys: name, default, min, max, unit)"
    )
    latex: str = Field(
        description="LaTeX representation of the formula for display in documentation and the UI"
    )
    category: str = Field(
        description="Functional category grouping related formulas (e.g. 'risk', 'classification')"
    )
    validity_range_min: float | None = Field(
        description="Minimum input value for which the formula is physically valid; null if unbounded"
    )
    validity_range_max: float | None = Field(
        description="Maximum input value for which the formula is physically valid; null if unbounded"
    )
    source: str = Field(
        description="Bibliographic reference or origin of the formula (e.g. DOI or author-year citation)"
    )
    module: str = Field(
        description="Aetharis module that owns and evaluates this formula (e.g. 'launch_risk', 'discovery_engine')"
    )
    is_system: bool = Field(
        description="True if the formula is a read-only system default, false if user-modifiable"
    )
    version: int = Field(description="Current version counter, incremented on each modification")
    created_at: datetime = Field(description="UTC timestamp when the formula was first created")
    updated_at: datetime | None = Field(
        description="UTC timestamp of the last modification, or null if never updated"
    )


class FormulaListResponse(BaseModel):
    """Paginated formula list."""

    formulas: list[FormulaResponse] = Field(description="Page of formula records")
    total: int = Field(description="Total number of formulas matching the query filters")
    offset: int = Field(description="Number of records skipped before this page")
    limit: int = Field(description="Maximum number of records returned in this page")


# -- Request schemas ---------------------------------------------------------


class FormulaUpdateRequest(BaseModel):
    """Partial update for a formula (all fields optional)."""

    expression: str | None = Field(
        None, description="Replacement expression in the formula DSL; null leaves it unchanged"
    )
    parameters: dict[str, Any] | None = Field(
        None, description="Replacement parameter definitions; null leaves them unchanged"
    )
    latex: str | None = Field(
        None, description="Replacement LaTeX representation; null leaves it unchanged"
    )
    name: str | None = Field(
        None, description="Updated human-readable display name; null leaves it unchanged"
    )
    description: str | None = Field(
        None, description="Updated scientific description; null leaves it unchanged"
    )
    category: str | None = Field(
        None, description="Updated functional category; null leaves it unchanged"
    )
    validity_range_min: float | None = Field(
        None, description="Updated minimum valid input value; null removes the lower bound"
    )
    validity_range_max: float | None = Field(
        None, description="Updated maximum valid input value; null removes the upper bound"
    )
    source: str | None = Field(
        None, description="Updated bibliographic reference; null leaves it unchanged"
    )
    change_summary: str = Field(
        "",
        description="Short human-readable summary of the changes being made, stored in version history",
    )


class FormulaPreviewRequest(BaseModel):
    """Preview evaluation with custom variables."""

    variables: dict[str, float | int] = Field(
        description="Variable bindings substituted into the expression for evaluation (keys: variable names, values: numeric values)"
    )
    expression_override: str | None = Field(
        None,
        description="Temporary expression to evaluate instead of the stored one; null uses the stored expression",
    )


class FormulaRevertRequest(BaseModel):
    """Revert to a specific version."""

    target_version: int = Field(
        description="Version number to restore; must be a historical version less than the current version"
    )


# -- Preview response --------------------------------------------------------


class FormulaPreviewResponse(BaseModel):
    """Result of formula preview evaluation."""

    result: float | Any = Field(
        description="Numeric result of evaluating the expression with the provided variables"
    )
    expression: str = Field(description="The expression that was evaluated (stored or overridden)")
    variables: dict[str, Any] = Field(
        description="Variable bindings used during evaluation, echoed back for traceability"
    )


# -- Version schemas ---------------------------------------------------------


class FormulaVersionResponse(BaseModel):
    """A single version snapshot.

    Note: ``changed_by`` intentionally excluded to avoid leaking admin
    UUIDs to non-admin callers (F-396).
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID = Field(description="Unique version record identifier")
    formula_id: uuid.UUID = Field(description="UUID of the formula this version belongs to")
    version: int = Field(description="Version counter at the time this snapshot was taken")
    expression: str = Field(description="Formula expression as it was at this version")
    parameters: dict[str, Any] = Field(
        description="Parameter definitions as they were at this version"
    )
    latex: str = Field(description="LaTeX representation as it was at this version")
    change_summary: str = Field(
        description="Human-readable summary of changes that produced this version"
    )
    created_at: datetime = Field(description="UTC timestamp when this version snapshot was created")


class FormulaVersionListResponse(BaseModel):
    """Version history for a formula."""

    versions: list[FormulaVersionResponse] = Field(
        description="Ordered list of version snapshots, most recent first"
    )
    current_version: int = Field(description="Version counter of the latest active formula")


# -- User override schemas ---------------------------------------------------


class UserFormulaOverrideResponse(BaseModel):
    """User-specific parameter override."""

    model_config = {"from_attributes": True}

    id: uuid.UUID = Field(description="Unique override record identifier")
    user_id: uuid.UUID = Field(
        description="UUID of the user who owns this override"
    )  # redundant (caller knows own ID via /auth/me) but kept for API stability (F-397)
    formula_key: str = Field(description="Machine-readable key of the formula being overridden")
    parameters: dict[str, Any] = Field(
        description="User-defined parameter values that replace the formula defaults for this user"
    )
    created_at: datetime = Field(description="UTC timestamp when the override was first created")
    updated_at: datetime = Field(
        description="UTC timestamp of the last modification to this override"
    )


class UserFormulaOverrideUpdate(BaseModel):
    """Create or update a user override."""

    parameters: dict[str, Any] = Field(
        description="Parameter values to apply as the user override, replacing existing values entirely"
    )

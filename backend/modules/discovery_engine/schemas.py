"""Pydantic request/response schemas for the Discovery Engine module."""

from __future__ import annotations

import uuid  # noqa: TC003
from datetime import datetime  # noqa: TC003
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, Field, model_validator

# -- Enums -------------------------------------------------------------------


class POIStatus(StrEnum):
    NEW = "new"
    REVIEWED = "reviewed"
    ARCHIVED = "archived"
    FALSE_POSITIVE = "false_positive"


class RulePriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# -- Request schemas ---------------------------------------------------------


_VALUE_REQUIRED_OPERATORS = frozenset({">", "<", ">=", "<=", "==", "!=", "between"})


class RuleConditionSchema(BaseModel):
    """A single condition within a discovery rule."""

    field: str = Field(..., min_length=1)
    operator: str = Field(..., pattern=r"^(>|<|>=|<=|==|!=|between|is_null|not_null)$")
    value: float | list[float] | bool | None = None
    catalog: str | None = None

    @model_validator(mode="after")
    def _check_value_required(self) -> Self:
        if self.operator in _VALUE_REQUIRED_OPERATORS and self.value is None:
            msg = f"Operator '{self.operator}' requires a non-null value"
            raise ValueError(msg)
        return self


class DiscoveryRuleCreate(BaseModel):
    """Create a custom discovery rule."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    conditions: list[RuleConditionSchema] = Field(..., min_length=1)
    priority: RulePriority = RulePriority.MEDIUM
    tags: list[str] = Field(default_factory=list)


class DiscoveryRuleUpdate(BaseModel):
    """Partial update for a discovery rule."""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    conditions: list[RuleConditionSchema] | None = None
    priority: RulePriority | None = None
    enabled: bool | None = None
    tags: list[str] | None = None


class ScanRequest(BaseModel):
    """Request to scan a sky region for POIs."""

    target: str | None = Field(None, max_length=200)
    ra: float | None = Field(None, ge=0, le=360)
    dec: float | None = Field(None, ge=-90, le=90)
    radius_deg: float = Field(0.1, ge=0.001, le=5.0)
    match_external: bool = False


class StatusUpdateRequest(BaseModel):
    """Update a POI's status."""

    status: POIStatus
    notes: str | None = None


class BatchPOIItem(BaseModel):
    """A single POI item for batch creation."""

    source_id: str = Field(..., min_length=1)
    ra: float = Field(..., ge=0, le=360)
    dec: float = Field(..., ge=-90, le=90)
    rule_id: str
    rule_name: str
    score: float = Field(0.0, ge=0, le=100)
    source_data: dict[str, Any] = Field(default_factory=dict)
    anomalies: list[dict[str, Any]] = Field(default_factory=list)


class BatchPOICreate(BaseModel):
    """Batch creation of POIs."""

    pois: list[BatchPOIItem] = Field(..., min_length=1, max_length=100)


class InterpretRequest(BaseModel):
    """Request LLM interpretation for a POI."""

    force: bool = False


# -- Response schemas --------------------------------------------------------


class DiscoveryRuleResponse(BaseModel):
    """Response for a single discovery rule."""

    id: uuid.UUID
    name: str
    description: str | None = None
    conditions: list[dict[str, Any]]
    priority: str
    enabled: bool
    is_preset: bool
    tags: list[str]
    created_at: datetime
    updated_at: datetime | None = None


class POIResponse(BaseModel):
    """Response for a single POI."""

    id: uuid.UUID
    source_id: str
    rule_id: uuid.UUID
    rule_name: str
    status: str
    score: float
    ra: float
    dec: float
    source_data: dict[str, Any]
    anomalies: list[dict[str, Any]]
    interpretation: str | None = None
    notes: str | None = None
    region: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    external_matches: list[ExternalMatchResponse] = Field(default_factory=list)


class POIListResponse(BaseModel):
    """Paginated list of POIs."""

    total: int
    pois: list[POIResponse]


class ScanResponse(BaseModel):
    """Response after scanning a sky region."""

    success: bool
    sources_scanned: int
    anomalies_found: int
    pois_found: int
    pois: list[POIResponse] = Field(default_factory=list)


class POIStatsResponse(BaseModel):
    """Discovery statistics."""

    total: int
    by_status: dict[str, int]
    avg_score: float
    high_priority: int = 0
    rules: dict[str, Any]


class InterpretResponse(BaseModel):
    """Response from LLM interpretation."""

    success: bool
    interpretation: str | None = None
    error: str | None = None


class ExternalMatchResponse(BaseModel):
    """Response for an external catalog match."""

    external_id: str
    source: str
    name: str
    object_type: str | None = None
    separation_arcsec: float
    confidence: float
    # Scientific fields -- #485
    magnitude: float | None = None
    magnitude_band: str | None = None  # "V", "B" (SIMBAD)
    magnitude_max: float | None = None  # VSX
    magnitude_min: float | None = None  # VSX
    period_days: float | None = None  # VSX
    variability_type: str | None = None  # VSX


class ToggleResponse(BaseModel):
    enabled: bool


class BatchCreateResponse(BaseModel):
    success: bool
    created: int
    failed: int
    errors: list[str] = Field(default_factory=list)


class StatusUpdateResponse(BaseModel):
    success: bool


# Rebuild forward reference
POIResponse.model_rebuild()

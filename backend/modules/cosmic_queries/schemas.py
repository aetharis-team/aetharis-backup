"""Pydantic request/response schemas for the Cosmic Queries module."""

from __future__ import annotations

import uuid  # noqa: TC003
from datetime import datetime  # noqa: TC003
from typing import Any

from pydantic import BaseModel, Field

from backend.shared.data_sources.vizier_catalogs import CatalogInfoSchema  # noqa: TC001


class QueryParams(BaseModel):
    """Parameters for a single catalog query."""

    ra: float = Field(..., ge=0, le=360)
    dec: float = Field(..., ge=-90, le=90)
    radius: float = Field(0.1, ge=0.001, le=5.0)
    limit: int = Field(500, ge=1, le=10000)
    offset: int = Field(0, ge=0)
    catalogs: list[str] = Field(default_factory=lambda: ["gaia"])


class CrossmatchParams(BaseModel):
    """Parameters for cross-match queries."""

    ra: float = Field(..., ge=0, le=360)
    dec: float = Field(..., ge=-90, le=90)
    radius: float = Field(0.1, ge=0.001, le=5.0)
    limit: int = Field(500, ge=1, le=5000)
    offset: int = Field(0, ge=0)
    max_sep_arcsec: float = Field(2.0, ge=0.5, le=10.0)
    include_2mass: bool = True
    include_sdss: bool = False
    include_allwise: bool = False
    include_panstarrs: bool = False
    include_galex: bool = False
    include_apass: bool = False
    include_hipparcos: bool = False


class AnomalyRequest(BaseModel):
    """Request body for anomaly detection."""

    data: list[dict[str, Any]] = Field(..., max_length=10000)
    sigma_threshold: float = Field(3.0, ge=0.1, le=100.0)
    detect_photometric: bool = True
    detect_astrometric: bool = True
    detect_color: bool = True
    detect_missing: bool = True


class InterpretAnomalyRequest(BaseModel):
    """Request body for LLM anomaly interpretation."""

    anomaly: dict[str, Any] = Field(
        ...,
        description="Anomaly data with keys: type, severity, sigma, description, source_id",
        max_length=50,
    )


class SavedQueryCreate(BaseModel):
    """Create a saved query."""

    name: str = Field(..., max_length=100)
    description: str | None = None
    query_params: dict[str, Any]


class SavedQueryUpdate(BaseModel):
    """Partial update for a saved query."""

    name: str | None = Field(None, max_length=100)
    description: str | None = None
    query_params: dict[str, Any] | None = None


# -- Response schemas ----------------------------------------------------------


class QueryResponse(BaseModel):
    """Response for catalog queries."""

    success: bool
    count: int
    total_fetched: int
    is_truncated: bool
    has_more: bool
    data: list[dict[str, Any]]
    message: str | None = None
    catalog: str | None = None


class CatalogsResponse(BaseModel):
    """Response listing available catalogs."""

    catalogs: dict[str, CatalogInfoSchema]


class ObjectResolveResponse(BaseModel):
    """Response for object name resolution."""

    name: str
    ra: float
    dec: float


class AnomalyResponse(BaseModel):
    """Response for anomaly detection."""

    success: bool
    total_sources: int
    sources_with_anomalies: int
    total_anomalies: int
    anomaly_rate: float
    by_type: dict[str, int]
    by_severity: dict[str, int]
    top_anomalies: list[dict[str, Any]]
    source_anomalies: dict[str, Any]


class InterpretAnomalyResponse(BaseModel):
    """Response for LLM anomaly interpretation."""

    success: bool
    interpretation: str | None = None
    error: str | None = None


class LLMStatusResponse(BaseModel):
    """Response for LLM service status."""

    available: bool
    provider: str | None = None
    model: str | None = None
    error: str | None = None


class QueryHistoryResponse(BaseModel):
    """Response for a single query history entry."""

    id: uuid.UUID
    catalog_type: str
    catalog_name: str
    query_params: dict[str, Any]
    result_count: int
    result_summary: dict[str, Any] | None = None
    display_label: str
    is_favorite: bool
    created_at: datetime


class SavedQueryResponse(BaseModel):
    """Response for a single saved query."""

    id: uuid.UUID
    name: str
    description: str | None = None
    query_params: dict[str, Any]
    created_at: datetime
    updated_at: datetime | None = None


class FavoriteResponse(BaseModel):
    is_favorite: bool


class InterpretQueryRequest(BaseModel):
    """Request body for natural-language query interpretation."""

    query: str = Field(..., min_length=1, max_length=500)
    context: dict[str, Any] | None = None


class InterpretQueryResponse(BaseModel):
    """Response for natural-language query interpretation."""

    success: bool
    intent: str | None = None
    object_name: str | None = None
    ra: float | None = None
    dec: float | None = None
    radius_deg: float | None = None
    catalogs: list[str] | None = None
    resolved_coords: dict[str, float] | None = None
    adql: str | None = None
    error: str | None = None


class HistoryLabelUpdate(BaseModel):
    """Update display label for a history entry."""

    display_label: str = Field(..., min_length=1, max_length=200)


# -- SED (Spectral Energy Distribution) --------------------------------------


class SEDMagnitude(BaseModel):
    """A single band magnitude measurement."""

    band: str = Field(..., max_length=50)
    value: float
    error: float | None = None


class SEDRequest(BaseModel):
    """Request body for SED construction."""

    magnitudes: list[SEDMagnitude] = Field(..., min_length=1, max_length=50)
    teff: float | None = Field(None, ge=1000, le=100000)


class SEDResponse(BaseModel):
    """Response for SED construction."""

    wavelengths_um: list[float]
    fluxes_jy: list[float]
    errors_jy: list[float | None]
    bands: list[str]
    blackbody_wavelengths_um: list[float] | None = None
    blackbody_fluxes_jy: list[float] | None = None

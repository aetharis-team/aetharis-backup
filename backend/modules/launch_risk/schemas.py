"""Pydantic request/response schemas for the Launch Risk module."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# -- Request schemas ----------------------------------------------------------


class RiskAssessmentRequest(BaseModel):
    """Request body for POST /assess."""

    launch_site: str = Field(..., min_length=1)
    target_orbit: str = Field(..., min_length=1)
    launch_datetime: str | None = None
    custom_altitude_km: float | None = Field(None, ge=200, le=36000)
    custom_inclination_deg: float | None = Field(None, ge=0, le=180)
    source: Literal["celestrak", "spacetrack", "combined"] = "celestrak"


# -- Component schemas --------------------------------------------------------


class RiskFactorsSchema(BaseModel):
    """Breakdown of 5 risk factors (0-100 total)."""

    debris_density: float
    collision_probability: float
    conjunction_events: float
    orbital_congestion: float
    temporal: float
    total: float


class RecommendationSchema(BaseModel):
    """Structured recommendation with metadata."""

    key: str  # i18n key (e.g., "altitudeAdjustment")
    text: str  # English fallback
    urgency: str  # "nominal", "caution", "warning", "critical"
    type: str  # "avoidance", "monitoring", "assessment", "general"
    delta_v_ms: float | None = None
    timing: str | None = None
    count: int | None = None


class HighRiskObjectSchema(BaseModel):
    """A close-approach space object."""

    norad_id: int
    name: str
    distance_km: float
    risk_level: str
    object_type: str | None = None
    object_alt_km: float | None = None
    trajectory_alt_km: float | None = None


class LaunchSiteSchema(BaseModel):
    """Launch site metadata."""

    name: str
    lat: float
    lon: float
    country: str
    operator: str
    description: str


class TargetOrbitSchema(BaseModel):
    """Target orbit metadata."""

    name: str
    alt_min: int
    alt_max: int
    typical_inc: float
    description: str
    use_cases: list[str]
    requires_equatorial: bool = False


# -- Response schemas ---------------------------------------------------------


class RiskAssessmentResponse(BaseModel):
    """Full risk assessment result."""

    overall_score: float
    risk_level: str
    success_probability: float  # 0-100 (percentage, capped at 99.5)
    collision_probability: float
    conjunction_events: int
    risk_factors: RiskFactorsSchema
    high_risk_objects: list[HighRiskObjectSchema]
    recommendations: list[RecommendationSchema]
    optimal_windows: list[dict[str, Any]]
    density_analysis: dict[str, Any]
    data_warnings: list[str] = Field(default_factory=list)


class LaunchSitesResponse(BaseModel):
    """List of launch sites."""

    sites: list[LaunchSiteSchema]
    count: int


class TargetOrbitsResponse(BaseModel):
    """List of target orbits."""

    orbits: list[TargetOrbitSchema]
    count: int


class OrbitalDataResponse(BaseModel):
    """Combined orbital data from Celestrak + SpaceTrack."""

    success: bool
    objects: list[dict[str, Any]]
    filtered_count: int
    by_type: dict[str, int]


class DataSourcesStatusResponse(BaseModel):
    """Status of data sources (Celestrak, SpaceTrack)."""

    celestrak: dict[str, Any]
    spacetrack: dict[str, Any]


class TLECategoriesResponse(BaseModel):
    """Available TLE categories from Celestrak."""

    categories: dict[str, str]


class TLEDataResponse(BaseModel):
    """TLE satellite data for a category."""

    category: str
    count: int
    satellites: list[dict[str, Any]]


class SpaceTrackStatusResponse(BaseModel):
    """SpaceTrack API availability status."""

    available: bool


class SpaceTrackObjectsResponse(BaseModel):
    """Tracked space objects from SpaceTrack."""

    count: int
    objects: list[dict[str, Any]]


class AssessmentHistoryItem(BaseModel):
    """Summary item for assessment history list."""

    id: str
    launch_site: str
    target_orbit: str
    overall_score: float
    risk_level: str
    created_at: str


class AssessmentHistoryResponse(BaseModel):
    """Paginated assessment history."""

    items: list[AssessmentHistoryItem]
    total: int


class AssessmentDetailResponse(RiskAssessmentResponse):
    """Full assessment detail with id and metadata."""

    id: str
    launch_site: str
    target_orbit: str
    created_at: str

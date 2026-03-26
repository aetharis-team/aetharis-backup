"""Pydantic request/response schemas for the Launch Risk module."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.shared.schemas import DataProvenance  # noqa: TC001

# -- Request schemas ----------------------------------------------------------


class RiskAssessmentRequest(BaseModel):
    """Request body for POST /assess."""

    launch_site: str = Field(
        ...,
        min_length=1,
        description="Launch site identifier key (e.g. 'cape-canaveral', 'baikonur')",
    )
    target_orbit: str = Field(
        ..., min_length=1, description="Target orbit identifier key (e.g. 'LEO', 'GEO', 'SSO')"
    )
    launch_datetime: str | None = Field(
        None,
        description="Requested launch date-time in ISO 8601 format; if None, uses current time",
    )
    custom_altitude_km: float | None = Field(
        None,
        ge=200,
        le=36000,
        description="Custom orbital altitude override in km (pos.earth.distance, UCD: phys.distance); range 200-36000 km",
    )
    custom_inclination_deg: float | None = Field(
        None,
        ge=0,
        le=180,
        description="Custom orbital inclination override in degrees (pos.earth.incl, UCD: pos.angDistance); range 0-180 deg",
    )
    source: Literal["celestrak", "spacetrack", "combined"] = Field(
        "celestrak",
        description="Data source for orbital population: 'celestrak', 'spacetrack', or 'combined'",
    )


# -- Component schemas --------------------------------------------------------


class RiskFactorsSchema(BaseModel):
    """Breakdown of 5 risk factors (0-100 total)."""

    debris_density: float = Field(description="Debris density sub-score contribution (0-20)")
    collision_probability: float = Field(
        description="Collision probability sub-score contribution (0-20)"
    )
    conjunction_events: float = Field(
        description="Conjunction events sub-score contribution (0-20)"
    )
    orbital_congestion: float = Field(
        description="Orbital congestion sub-score contribution (0-20)"
    )
    temporal: float = Field(description="Temporal risk sub-score contribution (0-20)")
    total: float = Field(description="Aggregate risk score sum of all 5 factors (0-100)")


class RecommendationSchema(BaseModel):
    """Structured recommendation with metadata."""

    key: str = Field(
        description="i18n translation key for the recommendation text (e.g. 'altitudeAdjustment')"
    )
    text: str = Field(description="English fallback text for the recommendation")
    urgency: str = Field(
        description="Urgency level: 'nominal', 'caution', 'warning', or 'critical'"
    )
    type: str = Field(
        description="Recommendation category: 'avoidance', 'monitoring', 'assessment', or 'general'"
    )
    delta_v_ms: float | None = Field(
        None,
        description="Required delta-V maneuver magnitude in m/s (phys.veloc.deltaV); None if not applicable",
    )
    timing: str | None = Field(
        None, description="Human-readable timing suggestion for the recommended action"
    )
    count: int | None = Field(
        None, description="Number of objects or events associated with this recommendation"
    )


class HighRiskObjectSchema(BaseModel):
    """A close-approach space object."""

    norad_id: int = Field(
        description="NORAD catalog number uniquely identifying the space object (meta.id;meta.number)"
    )
    name: str = Field(description="Official catalog name of the space object")
    distance_km: float = Field(
        description="Minimum approach distance to the planned trajectory in km (phys.distance)"
    )
    risk_level: str = Field(
        description="Risk classification for this object: 'low', 'moderate', 'high', or 'critical'"
    )
    object_type: str | None = Field(
        None,
        description="Space object type classification: 'DEBRIS', 'PAYLOAD', 'ROCKET BODY', etc.",
    )
    object_alt_km: float | None = Field(
        None,
        description="Current altitude of the tracked object in km above Earth surface (pos.earth.altitude)",
    )
    trajectory_alt_km: float | None = Field(
        None,
        description="Altitude of the planned launch trajectory at closest approach in km (pos.earth.altitude)",
    )


class LaunchSiteSchema(BaseModel):
    """Launch site metadata."""

    name: str = Field(description="Full display name of the launch site")
    lat: float = Field(
        description="Geographic latitude of the launch site in decimal degrees (pos.earth.lat)"
    )
    lon: float = Field(
        description="Geographic longitude of the launch site in decimal degrees (pos.earth.lon)"
    )
    country: str = Field(description="ISO country name or code where the launch site is located")
    operator: str = Field(description="Organization or agency operating the launch site")
    description: str = Field(
        description="Human-readable description of the launch site and its capabilities"
    )


class TargetOrbitSchema(BaseModel):
    """Target orbit metadata."""

    name: str = Field(
        description="Display name of the target orbit regime (e.g. 'Low Earth Orbit')"
    )
    alt_min: int = Field(
        description="Minimum altitude boundary of this orbit regime in km (pos.earth.altitude)"
    )
    alt_max: int = Field(
        description="Maximum altitude boundary of this orbit regime in km (pos.earth.altitude)"
    )
    typical_inc: float = Field(
        description="Typical orbital inclination for this regime in degrees (pos.angDistance)"
    )
    description: str = Field(
        description="Human-readable description of the orbit regime and its characteristics"
    )
    use_cases: list[str] = Field(
        description="List of typical mission use cases for this orbit regime"
    )
    requires_equatorial: bool = Field(
        False,
        description="True if this orbit requires a near-equatorial launch site (e.g. GEO direct)",
    )


class OptimalWindowSchema(BaseModel):
    """A single suggested launch window."""

    window_datetime: str = Field(
        description="ISO 8601 date-time string for the start of the suggested launch window"
    )
    window_hour_utc: int = Field(description="UTC hour of the launch window (0-23)")
    day_offset: int = Field(
        description="Number of days from today to this launch window (0 = today)"
    )
    day_label: str = Field(
        description="Human-readable day label (e.g. 'Today', 'Tomorrow', 'Day +3')"
    )
    hours_from_now: int = Field(
        description="Number of hours from the current time to this launch window"
    )
    risk_score: float = Field(
        description="Composite risk score for this window (0-100, lower is safer)"
    )
    risk_level: str = Field(
        description="Risk classification for this window: 'low', 'moderate', 'high', or 'critical'"
    )
    recommendation: str = Field(
        description="Human-readable launch recommendation for this specific window"
    )
    is_best: bool = Field(
        description="True if this window is the recommended optimal window among all candidates"
    )
    rank: int | None = Field(
        description="Rank of this window by safety score (1 = safest); None if not ranked"
    )


class DensityAnalysisSchema(BaseModel):
    """Orbital debris/satellite density analysis for a target shell."""

    model_config = ConfigDict(populate_by_name=True)

    total_objects: int = Field(
        description="Total number of tracked objects in the analyzed orbital shell"
    )
    debris_count: int = Field(description="Number of debris objects in the orbital shell")
    rocket_body_count: int = Field(description="Number of rocket body objects in the orbital shell")
    satellite_count: int = Field(
        description="Number of active and inactive satellites in the orbital shell"
    )
    altitude_band: str | None = Field(
        None, description="Human-readable altitude band label for this shell (e.g. '400-600 km')"
    )
    shell_volume_km3: float | None = Field(
        None, description="Volume of the analyzed orbital shell in km^3 (phys.volume)"
    )
    density_per_1000km3: float = Field(
        description="Object density per 1000 km^3 within the shell (stat.density)"
    )
    risk_level: str = Field(
        description="Density-derived risk classification: 'low', 'moderate', 'high', or 'critical'"
    )
    data_available: bool = Field(
        description="True if actual density data was available; False if using fallback estimates"
    )


class CelestrakStatusSchema(BaseModel):
    """Celestrak data source status."""

    available: bool = Field(
        description="True if the CelesTrak API is currently reachable and returning data"
    )
    categories: int = Field(description="Number of TLE category groups available from CelesTrak")


class SpaceTrackStatusSchema(BaseModel):
    """SpaceTrack data source status."""

    available: bool = Field(
        description="True if the Space-Track.org API is currently reachable and authenticated"
    )


# -- Response schemas ---------------------------------------------------------


class RiskAssessmentResponse(BaseModel):
    """Full risk assessment result."""

    overall_score: float = Field(
        description="Overall composite risk score from 0 (safest) to 100 (most dangerous)"
    )
    risk_level: str = Field(
        description="Overall risk classification: 'low', 'moderate', 'high', or 'critical'"
    )
    success_probability: float = Field(
        description="Estimated mission success probability as a percentage (0-100, capped at 99.5)"
    )
    collision_probability: float = Field(
        description="Estimated probability of collision with a tracked object (phys.probability)"
    )
    conjunction_events: int = Field(
        description="Number of conjunction events detected within the threat threshold distance"
    )
    risk_factors: RiskFactorsSchema = Field(
        description="Breakdown of the 5 individual risk factor sub-scores"
    )
    high_risk_objects: list[HighRiskObjectSchema] = Field(
        description="List of tracked objects posing the highest collision risk"
    )
    recommendations: list[RecommendationSchema] = Field(
        description="Ordered list of actionable safety recommendations"
    )
    optimal_windows: list[OptimalWindowSchema] = Field(
        description="Ranked list of suggested launch windows ordered by safety score"
    )
    density_analysis: DensityAnalysisSchema = Field(
        description="Orbital shell density analysis for the target orbit"
    )
    data_warnings: list[str] = Field(
        default_factory=list,
        description="Non-fatal data quality warnings encountered during assessment",
    )
    provenance: DataProvenance | None = Field(
        None,
        description="Data provenance metadata describing origin, freshness, and cache status",
    )


class LaunchSitesResponse(BaseModel):
    """List of launch sites."""

    sites: list[LaunchSiteSchema] = Field(description="List of available launch site records")
    count: int = Field(description="Total number of launch sites returned")


class TargetOrbitsResponse(BaseModel):
    """List of target orbits."""

    orbits: list[TargetOrbitSchema] = Field(
        description="List of available target orbit regime records"
    )
    count: int = Field(description="Total number of orbit regimes returned")


class OrbitalDataResponse(BaseModel):
    """Combined orbital data from Celestrak + SpaceTrack."""

    success: bool = Field(
        description="True if orbital data was retrieved successfully from at least one source"
    )
    objects: list[dict[str, Any]] = Field(
        description="List of orbital object records (TLE/OMM data as key-value dicts)"
    )
    filtered_count: int = Field(description="Number of objects after applying requested filters")
    by_type: dict[str, int] = Field(
        description="Object count grouped by type key (e.g. {'DEBRIS': 120, 'PAYLOAD': 45})"
    )
    provenance: DataProvenance | None = Field(
        None,
        description="Data provenance metadata describing origin, freshness, and cache status",
    )


class DataSourcesStatusResponse(BaseModel):
    """Status of data sources (Celestrak, SpaceTrack)."""

    celestrak: CelestrakStatusSchema = Field(
        description="Current availability and category count for the CelesTrak data source"
    )
    spacetrack: SpaceTrackStatusSchema = Field(
        description="Current availability status for the Space-Track.org data source"
    )


class TLECategoriesResponse(BaseModel):
    """Available TLE categories from Celestrak."""

    categories: dict[str, str] = Field(
        description="Mapping of category key to human-readable label for all available TLE groups"
    )


class TLEDataResponse(BaseModel):
    """TLE satellite data for a category."""

    category: str = Field(description="CelesTrak category key for which TLE data was fetched")
    count: int = Field(description="Number of satellite records returned in this response")
    satellites: list[dict[str, Any]] = Field(
        description="List of satellite records with TLE lines and metadata as key-value dicts"
    )
    warning: str | None = Field(
        None,
        description="Optional warning message if data is stale, partial, or from a fallback source",
    )
    provenance: DataProvenance | None = Field(
        None,
        description="Data provenance metadata describing origin, freshness, and cache status",
    )


class SpaceTrackStatusResponse(BaseModel):
    """SpaceTrack API availability status."""

    available: bool = Field(
        description="True if the Space-Track.org API is reachable and credentials are valid"
    )


class SpaceTrackObjectsResponse(BaseModel):
    """Tracked space objects from SpaceTrack."""

    count: int = Field(description="Total number of space objects returned from Space-Track.org")
    objects: list[dict[str, Any]] = Field(
        description="List of space object records from Space-Track.org as key-value dicts"
    )
    provenance: DataProvenance | None = Field(
        None,
        description="Data provenance metadata describing origin, freshness, and cache status",
    )


class AssessmentHistoryItem(BaseModel):
    """Summary item for assessment history list."""

    id: str = Field(description="Unique identifier (UUID) for the stored assessment record")
    launch_site: str = Field(description="Launch site identifier key used in this assessment")
    target_orbit: str = Field(description="Target orbit identifier key used in this assessment")
    overall_score: float = Field(
        description="Overall composite risk score recorded for this assessment (0-100)"
    )
    risk_level: str = Field(description="Risk classification recorded for this assessment")
    created_at: str = Field(
        description="ISO 8601 date-time string when this assessment was created"
    )


class AssessmentHistoryResponse(BaseModel):
    """Paginated assessment history."""

    items: list[AssessmentHistoryItem] = Field(
        description="Page of assessment history summary items"
    )
    total: int = Field(description="Total number of assessment records available across all pages")


class AssessmentDetailResponse(RiskAssessmentResponse):
    """Full assessment detail with id and metadata."""

    id: str = Field(description="Unique identifier (UUID) for this stored assessment record")
    launch_site: str = Field(description="Launch site identifier key used in this assessment")
    target_orbit: str = Field(description="Target orbit identifier key used in this assessment")
    created_at: str = Field(
        description="ISO 8601 date-time string when this assessment was persisted"
    )

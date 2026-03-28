"""Pydantic request/response schemas for the Cosmic Queries module."""

from __future__ import annotations

import uuid  # noqa: TC003
from datetime import datetime  # noqa: TC003
from typing import Any

from pydantic import BaseModel, Field

from backend.shared.data_sources.vizier_catalogs import CatalogInfoSchema  # noqa: TC001
from backend.shared.schemas import DataProvenance  # noqa: TC001


class QueryParams(BaseModel):
    """Parameters for a single catalog query."""

    ra: float = Field(
        ...,
        ge=0,
        le=360,
        description="Right Ascension in degrees (J2000 epoch, ICRS frame, 0-360). UCD: pos.eq.ra;meta.main",
    )
    dec: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Declination in degrees (J2000 epoch, ICRS frame, -90 to +90). UCD: pos.eq.dec;meta.main",
    )
    radius: float = Field(
        0.1, ge=0.001, le=5.0, description="Search cone radius in degrees (0.001 to 5.0)"
    )
    limit: int = Field(
        500, ge=1, le=10000, description="Maximum number of rows to return per catalog (1 to 10000)"
    )
    offset: int = Field(0, ge=0, description="Number of rows to skip for pagination")
    catalogs: list[str] = Field(
        default_factory=lambda: ["gaia"],
        description="List of catalog keys to query (e.g. ['gaia', '2mass'])",
    )


class CrossmatchParams(BaseModel):
    """Parameters for cross-match queries."""

    ra: float = Field(
        ...,
        ge=0,
        le=360,
        description="Right Ascension of the target in degrees (J2000 epoch, ICRS frame, 0-360). UCD: pos.eq.ra;meta.main",
    )
    dec: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Declination of the target in degrees (J2000 epoch, ICRS frame, -90 to +90). UCD: pos.eq.dec;meta.main",
    )
    radius: float = Field(
        0.1,
        ge=0.001,
        le=5.0,
        description="Search cone radius in degrees for the primary catalog query (0.001 to 5.0)",
    )
    limit: int = Field(
        500,
        ge=1,
        le=5000,
        description="Maximum number of primary catalog rows to return (1 to 5000)",
    )
    offset: int = Field(0, ge=0, description="Number of rows to skip for pagination")
    max_sep_arcsec: float = Field(
        2.0,
        ge=0.5,
        le=10.0,
        description="Maximum angular separation in arcseconds to consider a cross-match valid (0.5 to 10.0)",
    )
    include_2mass: bool = Field(
        True, description="Whether to include 2MASS near-infrared cross-match results"
    )
    include_sdss: bool = Field(
        False, description="Whether to include SDSS optical cross-match results"
    )
    include_allwise: bool = Field(
        False, description="Whether to include AllWISE mid-infrared cross-match results"
    )
    include_panstarrs: bool = Field(
        False, description="Whether to include Pan-STARRS optical cross-match results"
    )
    include_galex: bool = Field(
        False, description="Whether to include GALEX UV cross-match results"
    )
    include_apass: bool = Field(
        False, description="Whether to include APASS optical photometry cross-match results"
    )
    include_hipparcos: bool = Field(
        False, description="Whether to include Hipparcos astrometric cross-match results"
    )


class AnomalyRequest(BaseModel):
    """Request body for anomaly detection."""

    data: list[dict[str, Any]] = Field(
        ...,
        max_length=10000,
        description="List of source records to analyze, each a dict of column names to values (up to 10000 sources)",
    )
    sigma_threshold: float = Field(
        3.0,
        ge=0.1,
        le=100.0,
        description="Number of standard deviations above which a measurement is flagged as anomalous (0.1 to 100.0)",
    )
    detect_photometric: bool = Field(
        True,
        description="Whether to detect photometric anomalies (unusual magnitude values or colors)",
    )
    detect_astrometric: bool = Field(
        True,
        description="Whether to detect astrometric anomalies (unusual proper motion or parallax)",
    )
    detect_color: bool = Field(
        True,
        description="Whether to detect color anomalies (unusual color indices between photometric bands)",
    )
    detect_missing: bool = Field(
        True, description="Whether to flag sources with a high proportion of missing measurements"
    )


class InterpretAnomalyRequest(BaseModel):
    """Request body for LLM anomaly interpretation."""

    anomaly: dict[str, Any] = Field(
        ...,
        description="Anomaly data with keys: type, severity, sigma, description, source_id",
        max_length=50,
    )


class SavedQueryCreate(BaseModel):
    """Create a saved query."""

    name: str = Field(
        ...,
        max_length=100,
        description="User-defined name for the saved query (max 100 characters)",
    )
    description: str | None = Field(
        None, description="Optional human-readable description of the saved query's purpose"
    )
    query_params: dict[str, Any] = Field(
        description="Query parameters as a dict matching the QueryParams or CrossmatchParams schema"
    )


class SavedQueryUpdate(BaseModel):
    """Partial update for a saved query."""

    name: str | None = Field(
        None,
        max_length=100,
        description="New name for the saved query (max 100 characters); omit to leave unchanged",
    )
    description: str | None = Field(
        None, description="New description for the saved query; omit to leave unchanged"
    )
    query_params: dict[str, Any] | None = Field(
        None, description="Updated query parameters; omit to leave unchanged"
    )


# -- Response schemas ----------------------------------------------------------


class QueryResponse(BaseModel):
    """Response for catalog queries."""

    success: bool = Field(description="Whether the catalog query completed without errors")
    count: int = Field(description="Number of rows returned in this response (after limit/offset)")
    total_fetched: int = Field(
        description="Total number of rows fetched from the catalog before pagination"
    )
    is_truncated: bool = Field(
        description="Whether the result was truncated due to the limit parameter"
    )
    has_more: bool = Field(
        description="Whether additional rows are available beyond the current offset+count"
    )
    data: list[dict[str, Any]] = Field(
        description="List of source records; each dict maps column names to their values"
    )
    message: str | None = Field(
        None, description="Optional status or warning message from the query execution"
    )
    catalog: str | None = Field(
        None, description="Catalog key that was queried (e.g. 'gaia', '2mass')"
    )
    provenance: DataProvenance | None = Field(
        None,
        description="Data provenance metadata describing origin, freshness, and cache status",
    )


class CatalogsResponse(BaseModel):
    """Response listing available catalogs."""

    catalogs: dict[str, CatalogInfoSchema] = Field(
        description="Available catalogs keyed by their identifier (e.g. 'gaia', '2mass'), with full metadata"
    )


class ObjectResolveResponse(BaseModel):
    """Response for object name resolution."""

    name: str = Field(
        description="Resolved object name as returned by the SIMBAD/NED name resolver"
    )
    ra: float = Field(
        description="Right Ascension of the resolved object in degrees (J2000 epoch). UCD: pos.eq.ra;meta.main"
    )
    dec: float = Field(
        description="Declination of the resolved object in degrees (J2000 epoch). UCD: pos.eq.dec;meta.main"
    )
    type: str = Field(
        default="astronomical",
        description="Object type: 'astronomical' for SIMBAD objects, 'satellite' for Earth-orbiting satellites",
    )
    norad_id: int | None = Field(
        default=None,
        description="NORAD catalog ID for satellites; null for astronomical objects",
    )


class AnomalyResponse(BaseModel):
    """Response for anomaly detection."""

    success: bool = Field(description="Whether the anomaly detection completed without errors")
    total_sources: int = Field(description="Total number of sources analyzed in the input dataset")
    sources_with_anomalies: int = Field(
        description="Number of sources for which at least one anomaly was detected"
    )
    total_anomalies: int = Field(
        description="Total count of individual anomalies detected across all sources"
    )
    anomaly_rate: float = Field(
        description="Fraction of sources with at least one anomaly (sources_with_anomalies / total_sources)"
    )
    by_type: dict[str, int] = Field(
        description="Anomaly counts grouped by type (e.g. {'photometric': 5, 'astrometric': 2})"
    )
    by_severity: dict[str, int] = Field(
        description="Anomaly counts grouped by severity level (e.g. {'high': 3, 'medium': 4})"
    )
    top_anomalies: list[dict[str, Any]] = Field(
        description="Most significant anomalies sorted by severity; each dict contains type, severity, sigma, description and source_id"
    )
    source_anomalies: dict[str, Any] = Field(
        description="Per-source anomaly details keyed by source identifier; each value is a list of anomaly dicts"
    )


class InterpretAnomalyResponse(BaseModel):
    """Response for LLM anomaly interpretation."""

    success: bool = Field(
        description="Whether the LLM interpretation request completed successfully"
    )
    interpretation: str | None = Field(
        None, description="Human-readable interpretation of the anomaly generated by the LLM"
    )
    error: str | None = Field(
        None, description="Error message if the interpretation failed, null on success"
    )


class LLMStatusResponse(BaseModel):
    """Response for LLM service status."""

    available: bool = Field(
        description="Whether the LLM service is currently available and reachable"
    )
    provider: str | None = Field(
        None, description="LLM provider name (e.g. 'lmstudio', 'openai'); null if unavailable"
    )
    model: str | None = Field(
        None,
        description="Active model identifier being served (e.g. 'mistral-7b'); null if unavailable",
    )
    error: str | None = Field(
        None,
        description="Error message describing why the LLM service is unavailable; null if available",
    )


class QueryHistoryResponse(BaseModel):
    """Response for a single query history entry."""

    id: uuid.UUID = Field(description="Unique identifier for this history entry")
    catalog_type: str = Field(
        description="Type of query performed (e.g. 'cone_search', 'crossmatch')"
    )
    catalog_name: str = Field(description="Name of the primary catalog queried (e.g. 'Gaia DR3')")
    query_params: dict[str, Any] = Field(
        description="Snapshot of the query parameters used, as a dict"
    )
    result_count: int = Field(description="Number of sources returned by the query")
    result_summary: dict[str, Any] | None = Field(
        None,
        description="Optional summary statistics of the query result (e.g. magnitude range, sky area)",
    )
    display_label: str = Field(
        description="User-facing label shown in the history list (auto-generated or user-edited)"
    )
    is_favorite: bool = Field(
        description="Whether the user has marked this history entry as a favorite"
    )
    created_at: datetime = Field(description="UTC timestamp when the query was executed")


class SavedQueryResponse(BaseModel):
    """Response for a single saved query."""

    id: uuid.UUID = Field(description="Unique identifier for this saved query")
    name: str = Field(description="User-defined name for the saved query")
    description: str | None = Field(
        None, description="Optional user-provided description of the saved query's purpose"
    )
    query_params: dict[str, Any] = Field(description="Stored query parameters as a dict")
    created_at: datetime = Field(description="UTC timestamp when the query was saved")
    updated_at: datetime | None = Field(
        None, description="UTC timestamp of the last update; null if never updated"
    )


class FavoriteResponse(BaseModel):
    is_favorite: bool = Field(
        description="Current favorite status of the history entry after the toggle operation"
    )


class InterpretQueryRequest(BaseModel):
    """Request body for natural-language query interpretation."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Natural-language query string to interpret (e.g. 'Show me stars near Betelgeuse')",
    )
    context: dict[str, Any] | None = Field(
        None,
        description="Optional contextual hints for the interpreter (e.g. current viewport center, active catalogs)",
    )


class InterpretQueryResponse(BaseModel):
    """Response for natural-language query interpretation."""

    success: bool = Field(
        description="Whether the natural-language query was successfully interpreted"
    )
    intent: str | None = Field(
        None,
        description="Detected query intent (e.g. 'cone_search', 'crossmatch', 'anomaly_detection')",
    )
    object_name: str | None = Field(
        None,
        description="Astronomical object name extracted from the query (e.g. 'Betelgeuse', 'M31')",
    )
    ra: float | None = Field(
        None,
        description="Right Ascension extracted or resolved from the query in degrees. UCD: pos.eq.ra;meta.main",
    )
    dec: float | None = Field(
        None,
        description="Declination extracted or resolved from the query in degrees. UCD: pos.eq.dec;meta.main",
    )
    radius_deg: float | None = Field(
        None, description="Search radius extracted from the query in degrees"
    )
    catalogs: list[str] | None = Field(
        None, description="List of catalog keys inferred from the query (e.g. ['gaia', '2mass'])"
    )
    resolved_coords: dict[str, float] | None = Field(
        None,
        description="Coordinates resolved from an object name, as {'ra': float, 'dec': float} in degrees",
    )
    adql: str | None = Field(
        None,
        description="ADQL query string generated from the natural-language input, if applicable",
    )
    error: str | None = Field(
        None, description="Error message if the interpretation failed; null on success"
    )


class HistoryLabelUpdate(BaseModel):
    """Update display label for a history entry."""

    display_label: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="New display label to set for the history entry (1 to 200 characters)",
    )


# -- SED (Spectral Energy Distribution) --------------------------------------


class SEDMagnitude(BaseModel):
    """A single band magnitude measurement."""

    band: str = Field(
        ...,
        max_length=50,
        description="Photometric band identifier (e.g. 'G', 'J', 'SDSS_r'); max 50 characters",
    )
    value: float = Field(
        description="Magnitude measurement in the specified band (AB or Vega system depending on the band)"
    )
    error: float | None = Field(
        None, description="1-sigma measurement uncertainty in magnitudes; null if not available"
    )


class SEDRequest(BaseModel):
    """Request body for SED construction."""

    magnitudes: list[SEDMagnitude] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="List of band magnitude measurements to build the SED from (1 to 50 bands)",
    )
    teff: float | None = Field(
        None,
        ge=1000,
        le=100000,
        description="Effective temperature in Kelvin for blackbody overlay (1000 to 100000 K); null to omit blackbody curve",
    )


class SEDResponse(BaseModel):
    """Response for SED construction."""

    wavelengths_um: list[float] = Field(
        description="Effective wavelengths of the photometric bands in micrometers, one per input magnitude"
    )
    fluxes_jy: list[float] = Field(
        description="Flux density values in Janskys converted from the input magnitudes, one per band"
    )
    errors_jy: list[float | None] = Field(
        description="1-sigma flux density uncertainties in Janskys; null entries where no magnitude error was provided"
    )
    bands: list[str] = Field(
        description="Band identifiers in the same order as wavelengths_um and fluxes_jy"
    )
    blackbody_wavelengths_um: list[float] | None = Field(
        None,
        description="Wavelength grid in micrometers for the blackbody curve overlay; null if no Teff was provided",
    )
    blackbody_fluxes_jy: list[float] | None = Field(
        None,
        description="Blackbody flux densities in Janskys normalized to the observed SED; null if no Teff was provided",
    )

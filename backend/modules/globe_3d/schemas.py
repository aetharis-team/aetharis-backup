"""Pydantic request/response schemas for the Globe 3D module."""

from __future__ import annotations

import re
import uuid  # noqa: TC003
from datetime import datetime  # noqa: TC003
from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend.shared.schemas import DataProvenance  # noqa: TC001

# -- Component schemas --------------------------------------------------------


class CameraPosition(BaseModel):
    """3D camera position on the globe."""

    longitude: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Camera longitude on the globe in decimal degrees (pos.earth.lon); range -180 to 180",
    )
    latitude: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Camera latitude on the globe in decimal degrees (pos.earth.lat); range -90 to 90",
    )
    height: float = Field(
        ...,
        gt=0,
        description="Camera height above the ellipsoid surface in meters; must be positive",
    )


# -- Request schemas ----------------------------------------------------------


class SavedViewCreate(BaseModel):
    """Create a saved globe view."""

    name: str = Field(
        ..., max_length=100, description="Display name for the saved view, max 100 characters"
    )
    description: str | None = Field(
        None, description="Optional human-readable description of what this saved view shows"
    )
    camera_position: CameraPosition = Field(
        description="3D camera position (longitude, latitude, height) for this view"
    )
    camera_orientation: dict[str, Any] | None = Field(
        None,
        description="Cesium camera orientation dict (heading, pitch, roll in radians); None for default",
    )
    tracked_object_ids: list[int] | None = Field(
        None,
        description="List of NORAD IDs of objects to highlight in this view; None means no specific tracking",
    )
    filters: dict[str, Any] | None = Field(
        None,
        description="Active globe filter state as a key-value dict (object types, altitude range, etc.); None for no filters",
    )


class SavedViewUpdate(BaseModel):
    """Partial update for a saved view."""

    name: str | None = Field(
        None,
        max_length=100,
        description="Updated display name for the saved view, max 100 characters; None to leave unchanged",
    )
    description: str | None = Field(
        None, description="Updated description for the saved view; None to leave unchanged"
    )
    camera_position: CameraPosition | None = Field(
        None, description="Updated 3D camera position; None to leave unchanged"
    )
    camera_orientation: dict[str, Any] | None = Field(
        None, description="Updated Cesium camera orientation dict; None to leave unchanged"
    )
    tracked_object_ids: list[int] | None = Field(
        None, description="Updated list of NORAD IDs to highlight; None to leave unchanged"
    )
    filters: dict[str, Any] | None = Field(
        None, description="Updated globe filter state dict; None to leave unchanged"
    )
    is_default: bool | None = Field(
        None,
        description="Set to True to make this the user's default view; False to unset; None to leave unchanged",
    )


class TrackedObjectCreate(BaseModel):
    """Start tracking a satellite."""

    norad_id: int = Field(
        ...,
        gt=0,
        description="NORAD catalog number of the satellite to track (meta.id;meta.number); must be positive",
    )
    custom_label: str | None = Field(
        None,
        max_length=100,
        description="Optional user-defined display label for this object, max 100 characters",
    )
    custom_color: str | None = Field(
        None,
        description="Optional display color as a hex string in #RRGGBB format (e.g. '#FF5733')",
    )
    notes: str | None = Field(
        None, description="Optional free-text notes about this tracked object"
    )
    is_favorite: bool = Field(
        False, description="True to mark this object as a user favorite for quick access"
    )

    @field_validator("custom_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^#[0-9A-Fa-f]{6}$", v):
            msg = "custom_color must be a hex color in #RRGGBB format"
            raise ValueError(msg)
        return v


class TrackedObjectUpdate(BaseModel):
    """Partial update for a tracked object."""

    custom_label: str | None = Field(
        None,
        max_length=100,
        description="Updated display label for this object, max 100 characters; None to leave unchanged",
    )
    custom_color: str | None = Field(
        None,
        description="Updated display color as a hex string in #RRGGBB format; None to leave unchanged",
    )
    notes: str | None = Field(None, description="Updated free-text notes; None to leave unchanged")
    is_favorite: bool | None = Field(
        None, description="Updated favorite flag; None to leave unchanged"
    )

    @field_validator("custom_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^#[0-9A-Fa-f]{6}$", v):
            msg = "custom_color must be a hex color in #RRGGBB format"
            raise ValueError(msg)
        return v


class CZMLGenerateRequest(BaseModel):
    """Request body for CZML generation."""

    norad_ids: list[int] | None = Field(
        None,
        description="Explicit list of NORAD IDs to include in the CZML output; None to use category instead",
    )
    category: str | None = Field(
        None,
        description="CelesTrak category key to fetch objects from (e.g. 'stations', 'active'); used if norad_ids is None",
    )
    propagation_minutes: int = Field(
        90,
        ge=1,
        le=1440,
        description="Duration to propagate orbits forward for CZML track generation in minutes; range 1-1440",
    )
    step_seconds: int = Field(
        60,
        ge=1,
        le=3600,
        description="Time step between SGP4 propagation samples in seconds; range 1-3600",
    )
    max_objects: int = Field(
        500,
        ge=1,
        le=10000,
        description="Maximum number of objects to include in the CZML output; range 1-10000",
    )
    altitude_min: float | None = Field(
        None,
        ge=0,
        description="Minimum altitude filter in km above Earth surface (pos.earth.altitude); None for no lower bound",
    )
    altitude_max: float | None = Field(
        None,
        ge=0,
        description="Maximum altitude filter in km above Earth surface (pos.earth.altitude); None for no upper bound",
    )
    object_type: str | None = Field(
        None,
        description="Filter by object type: 'DEBRIS', 'PAYLOAD', 'ROCKET BODY', etc.; None for all types",
    )


class GroundTrackParams(BaseModel):
    """Query parameters for ground track."""

    duration_minutes: int = Field(
        90,
        ge=1,
        le=1440,
        description="Duration for which to compute the ground track in minutes; range 1-1440",
    )
    step_seconds: int = Field(
        60,
        ge=1,
        le=3600,
        description="Time step between ground track sample points in seconds; range 1-3600",
    )


class VisibilityParams(BaseModel):
    """Request body for visibility check."""

    observer_lat: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Observer geographic latitude in decimal degrees (pos.earth.lat); range -90 to 90",
    )
    observer_lon: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Observer geographic longitude in decimal degrees (pos.earth.lon); range -180 to 180",
    )
    observer_alt: float = Field(
        0,
        ge=0,
        description="Observer altitude above sea level in meters (pos.earth.altitude); defaults to 0 (sea level)",
    )


# -- Response schemas ---------------------------------------------------------


class SavedViewResponse(BaseModel):
    """Response for a saved view."""

    id: uuid.UUID = Field(description="Unique UUID identifier for this saved view record")
    user_id: uuid.UUID | None = Field(
        None,
        description="UUID of the user who owns this saved view; None for anonymous or shared views",
    )
    name: str = Field(description="Display name of the saved view")
    description: str | None = Field(
        None, description="Human-readable description of this saved view"
    )
    camera_position: dict[str, Any] = Field(
        description="Serialized camera position dict (longitude, latitude, height)"
    )
    camera_orientation: dict[str, Any] | None = Field(
        None,
        description="Serialized Cesium camera orientation dict (heading, pitch, roll); None if default",
    )
    tracked_object_ids: list[int] | None = Field(
        None, description="List of NORAD IDs highlighted in this view; None if no specific tracking"
    )
    filters: dict[str, Any] | None = Field(
        None, description="Active globe filter state dict at time of save; None if no filters"
    )
    is_default: bool = Field(description="True if this is the user's designated default globe view")
    created_at: datetime = Field(description="UTC date-time when this saved view was created")
    updated_at: datetime | None = Field(
        None, description="UTC date-time of the most recent update; None if never updated"
    )


class TrackedObjectResponse(BaseModel):
    """Response for a tracked object."""

    id: uuid.UUID = Field(description="Unique UUID identifier for this tracked object record")
    user_id: uuid.UUID | None = Field(
        None,
        description="UUID of the user who added this tracked object; None for anonymous tracking",
    )
    norad_id: int = Field(
        description="NORAD catalog number of the tracked satellite (meta.id;meta.number)"
    )
    custom_label: str | None = Field(
        None, description="User-defined display label for this object; None if not set"
    )
    custom_color: str | None = Field(
        None,
        description="User-defined display color as a hex #RRGGBB string; None if using default color",
    )
    notes: str | None = Field(
        None, description="User free-text notes about this tracked object; None if not set"
    )
    is_favorite: bool = Field(description="True if the user has marked this object as a favorite")
    created_at: datetime = Field(
        description="UTC date-time when this object was added to the user's tracking list"
    )


class CZMLResponse(BaseModel):
    """Response with CZML data for Cesium."""

    czml: list[dict[str, Any]] = Field(
        description="CZML document as a list of packets (first packet is the document header)"
    )
    object_count: int = Field(description="Number of space objects included in the CZML document")
    warnings: list[str] = Field(
        [],
        description="Non-fatal warnings encountered during CZML generation (e.g. stale TLE data)",
    )
    provenance: DataProvenance | None = Field(
        None,
        description="Data provenance metadata describing origin, freshness, and cache status",
    )


class GroundTrackPoint(BaseModel):
    """A single point on a ground track."""

    lat: float = Field(
        description="Sub-satellite point latitude in decimal degrees (pos.earth.lat)"
    )
    lon: float = Field(
        description="Sub-satellite point longitude in decimal degrees (pos.earth.lon)"
    )
    alt_km: float = Field(
        description="Satellite altitude above Earth surface at this point in km (pos.earth.altitude)"
    )
    time: str = Field(
        description="ISO 8601 UTC date-time string for this ground track sample point"
    )


class GroundTrackResponse(BaseModel):
    """Response for a satellite ground track."""

    norad_id: int = Field(
        description="NORAD catalog number of the satellite whose ground track is returned (meta.id;meta.number)"
    )
    points: list[GroundTrackPoint] = Field(
        description="Ordered list of ground track sample points over the requested duration"
    )
    duration_minutes: int = Field(
        description="Actual propagation duration used to compute this ground track in minutes"
    )


class VisibilityResponse(BaseModel):
    """Response for a visibility check."""

    norad_id: int = Field(
        description="NORAD catalog number of the checked satellite (meta.id;meta.number)"
    )
    altitude_deg: float = Field(
        description="Satellite elevation angle above the observer's horizon in degrees (pos.angDistance)"
    )
    azimuth_deg: float = Field(
        description="Satellite azimuth angle measured clockwise from north in degrees (pos.azimuth)"
    )
    distance_km: float = Field(
        description="Slant range distance from observer to satellite in km (phys.distance)"
    )
    is_visible: bool = Field(
        description="True if the satellite is above the horizon (altitude_deg > 0) from the observer's location"
    )


class OrbitalInfoResponse(BaseModel):
    """Response for orbital parameters."""

    norad_id: int = Field(
        description="NORAD catalog number of the queried satellite (meta.id;meta.number)"
    )
    inclination_deg: float | None = Field(
        None,
        description="Orbital inclination in degrees relative to the equatorial plane (pos.angDistance); None if unavailable",
    )
    eccentricity: float | None = Field(
        None,
        description="Orbital eccentricity (dimensionless, 0=circular, 0-1=elliptical); None if unavailable",
    )
    period_minutes: float | None = Field(
        None,
        description="Orbital period in minutes for one complete revolution (time.period); None if unavailable",
    )
    altitude_km_approx: float | None = Field(
        None,
        description="Approximate mean orbital altitude in km above Earth surface (pos.earth.altitude); None if unavailable",
    )
    orbit_type: str | None = Field(
        None,
        description="Derived orbit type label (e.g. 'LEO', 'MEO', 'GEO', 'HEO'); None if undetermined",
    )
    raan_deg: float | None = Field(
        None,
        description="Right Ascension of the Ascending Node in degrees (pos.earth.lon.asc, UCD: pos.angDistance); None if unavailable",
    )
    arg_perigee_deg: float | None = Field(
        None, description="Argument of perigee in degrees (pos.angDistance); None if unavailable"
    )
    mean_motion_rev_day: float | None = Field(
        None,
        description="Mean motion in revolutions per day (src.orbital.meanMotion); None if unavailable",
    )
    error: str | None = Field(
        None,
        description="Error message if orbital parameters could not be computed; None on success",
    )

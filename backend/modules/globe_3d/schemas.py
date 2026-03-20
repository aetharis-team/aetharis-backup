"""Pydantic request/response schemas for the Globe 3D module."""

from __future__ import annotations

import re
import uuid  # noqa: TC003
from datetime import datetime  # noqa: TC003
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

# -- Component schemas --------------------------------------------------------


class CameraPosition(BaseModel):
    """3D camera position on the globe."""

    longitude: float = Field(..., ge=-180, le=180)
    latitude: float = Field(..., ge=-90, le=90)
    height: float = Field(..., gt=0)


# -- Request schemas ----------------------------------------------------------


class SavedViewCreate(BaseModel):
    """Create a saved globe view."""

    name: str = Field(..., max_length=100)
    description: str | None = None
    camera_position: CameraPosition
    camera_orientation: dict[str, Any] | None = None
    tracked_object_ids: list[int] | None = None
    filters: dict[str, Any] | None = None


class SavedViewUpdate(BaseModel):
    """Partial update for a saved view."""

    name: str | None = Field(None, max_length=100)
    description: str | None = None
    camera_position: CameraPosition | None = None
    camera_orientation: dict[str, Any] | None = None
    tracked_object_ids: list[int] | None = None
    filters: dict[str, Any] | None = None
    is_default: bool | None = None


class TrackedObjectCreate(BaseModel):
    """Start tracking a satellite."""

    norad_id: int = Field(..., gt=0)
    custom_label: str | None = Field(None, max_length=100)
    custom_color: str | None = None
    notes: str | None = None
    is_favorite: bool = False

    @field_validator("custom_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^#[0-9A-Fa-f]{6}$", v):
            msg = "custom_color must be a hex color in #RRGGBB format"
            raise ValueError(msg)
        return v


class TrackedObjectUpdate(BaseModel):
    """Partial update for a tracked object."""

    custom_label: str | None = Field(None, max_length=100)
    custom_color: str | None = None
    notes: str | None = None
    is_favorite: bool | None = None

    @field_validator("custom_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^#[0-9A-Fa-f]{6}$", v):
            msg = "custom_color must be a hex color in #RRGGBB format"
            raise ValueError(msg)
        return v


class CZMLGenerateRequest(BaseModel):
    """Request body for CZML generation."""

    norad_ids: list[int] | None = None
    category: str | None = None
    propagation_minutes: int = Field(90, ge=1, le=1440)
    step_seconds: int = Field(60, ge=1, le=3600)
    max_objects: int = Field(500, ge=1, le=10000)
    altitude_min: float | None = Field(None, ge=0)
    altitude_max: float | None = Field(None, ge=0)
    object_type: str | None = None
    source: Literal["celestrak", "spacetrack", "combined"] = "celestrak"


class GroundTrackParams(BaseModel):
    """Query parameters for ground track."""

    duration_minutes: int = Field(90, ge=1, le=1440)
    step_seconds: int = Field(60, ge=1, le=3600)
    source: Literal["celestrak", "spacetrack", "combined"] = "celestrak"


class VisibilityParams(BaseModel):
    """Request body for visibility check."""

    observer_lat: float = Field(..., ge=-90, le=90)
    observer_lon: float = Field(..., ge=-180, le=180)
    observer_alt: float = Field(0, ge=0)
    source: Literal["celestrak", "spacetrack", "combined"] = "celestrak"


# -- Response schemas ---------------------------------------------------------


class SavedViewResponse(BaseModel):
    """Response for a saved view."""

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    camera_position: dict[str, Any]
    camera_orientation: dict[str, Any] | None = None
    tracked_object_ids: list[int] | None = None
    filters: dict[str, Any] | None = None
    is_default: bool
    created_at: datetime
    updated_at: datetime | None = None


class TrackedObjectResponse(BaseModel):
    """Response for a tracked object."""

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    norad_id: int
    custom_label: str | None = None
    custom_color: str | None = None
    notes: str | None = None
    is_favorite: bool
    created_at: datetime


class CZMLResponse(BaseModel):
    """Response with CZML data for Cesium."""

    czml: list[dict[str, Any]]
    object_count: int


class GroundTrackPoint(BaseModel):
    """A single point on a ground track."""

    lat: float
    lon: float
    alt_km: float
    time: str


class GroundTrackResponse(BaseModel):
    """Response for a satellite ground track."""

    norad_id: int
    points: list[GroundTrackPoint]
    duration_minutes: int


class VisibilityResponse(BaseModel):
    """Response for a visibility check."""

    norad_id: int
    altitude_deg: float
    azimuth_deg: float
    distance_km: float
    is_visible: bool


class OrbitalInfoResponse(BaseModel):
    """Response for orbital parameters."""

    norad_id: int
    inclination_deg: float | None = None
    eccentricity: float | None = None
    period_minutes: float | None = None
    altitude_km_approx: float | None = None
    orbit_type: str | None = None
    raan_deg: float | None = None
    arg_perigee_deg: float | None = None
    mean_motion_rev_day: float | None = None
    error: str | None = None

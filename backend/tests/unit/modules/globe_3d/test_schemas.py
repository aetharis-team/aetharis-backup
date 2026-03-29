"""Tests for Globe 3D Pydantic schemas -- validation rules."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from backend.modules.globe_3d.schemas import (
    CameraPosition,
    CZMLGenerateRequest,
    CZMLResponse,
    GroundTrackParams,
    SavedViewCreate,
    SavedViewResponse,
    SavedViewUpdate,
    TrackedObjectCreate,
    TrackedObjectResponse,
    TrackedObjectUpdate,
    VisibilityParams,
)

pytestmark = pytest.mark.unit

# -- SavedViewCreate ----------------------------------------------------------


class TestSavedViewCreate:
    def test_valid_minimal(self):
        sv = SavedViewCreate(
            name="Test",
            camera_position=CameraPosition(longitude=0.0, latitude=0.0, height=1000),
        )
        assert sv.name == "Test"

    def test_camera_position_required(self):
        with pytest.raises(ValidationError):
            SavedViewCreate(name="X")

    def test_longitude_bounds(self):
        with pytest.raises(ValidationError):
            SavedViewCreate(
                name="X",
                camera_position=CameraPosition.model_validate(
                    {"longitude": 200, "latitude": 0, "height": 1000}
                ),
            )

    def test_latitude_bounds(self):
        with pytest.raises(ValidationError):
            SavedViewCreate(
                name="X",
                camera_position=CameraPosition.model_validate(
                    {"longitude": 0, "latitude": -100, "height": 1000}
                ),
            )

    def test_height_must_be_positive(self):
        with pytest.raises(ValidationError):
            SavedViewCreate(
                name="X",
                camera_position=CameraPosition.model_validate(
                    {"longitude": 0, "latitude": 0, "height": -1}
                ),
            )

    def test_optional_fields(self):
        sv = SavedViewCreate(
            name="Full",
            description="A view",
            camera_position=CameraPosition(longitude=2.35, latitude=48.86, height=10_000_000),
            camera_orientation={"heading": 0, "pitch": -90, "roll": 0},
            tracked_object_ids=[25544, 48274],
            filters={"category": "stations"},
        )
        assert sv.description == "A view"
        assert sv.tracked_object_ids == [25544, 48274]


class TestSavedViewUpdate:
    def test_all_optional(self):
        su = SavedViewUpdate()
        assert su.name is None
        assert su.camera_position is None

    def test_partial_update(self):
        su = SavedViewUpdate(name="New Name")
        assert su.name == "New Name"


# -- TrackedObjectCreate ------------------------------------------------------


class TestTrackedObjectCreate:
    def test_valid(self):
        to = TrackedObjectCreate(norad_id=25544)
        assert to.norad_id == 25544

    def test_norad_id_must_be_positive(self):
        with pytest.raises(ValidationError):
            TrackedObjectCreate(norad_id=0)

    def test_norad_id_negative(self):
        with pytest.raises(ValidationError):
            TrackedObjectCreate(norad_id=-1)

    def test_custom_color_hex_format(self):
        to = TrackedObjectCreate(norad_id=25544, custom_color="#FF0000")
        assert to.custom_color == "#FF0000"

    def test_custom_color_invalid(self):
        with pytest.raises(ValidationError):
            TrackedObjectCreate(norad_id=25544, custom_color="red")

    def test_custom_color_wrong_length(self):
        with pytest.raises(ValidationError):
            TrackedObjectCreate(norad_id=25544, custom_color="#FFF")


class TestTrackedObjectUpdate:
    def test_all_optional(self):
        tu = TrackedObjectUpdate()
        assert tu.custom_label is None


# -- CZMLGenerateRequest ------------------------------------------------------


class TestCZMLGenerateRequest:
    def test_by_norad_ids(self):
        req = CZMLGenerateRequest(norad_ids=[25544, 48274])
        assert req.norad_ids == [25544, 48274]

    def test_by_category(self):
        req = CZMLGenerateRequest(category="stations")
        assert req.category == "stations"

    def test_propagation_minutes_bounds(self):
        with pytest.raises(ValidationError):
            CZMLGenerateRequest(norad_ids=[25544], propagation_minutes=0)

    def test_propagation_minutes_max(self):
        with pytest.raises(ValidationError):
            CZMLGenerateRequest(norad_ids=[25544], propagation_minutes=1441)

    def test_step_seconds_bounds(self):
        with pytest.raises(ValidationError):
            CZMLGenerateRequest(norad_ids=[25544], step_seconds=0)

    def test_step_seconds_max(self):
        with pytest.raises(ValidationError):
            CZMLGenerateRequest(norad_ids=[25544], step_seconds=3601)

    def test_defaults(self):
        req = CZMLGenerateRequest(norad_ids=[25544])
        assert req.propagation_minutes == 90
        assert req.step_seconds == 60

    def test_max_objects_accepts_15000(self):
        """GH-547: max_objects upper bound raised to 15000."""
        req = CZMLGenerateRequest(norad_ids=[25544], max_objects=15000)
        assert req.max_objects == 15000

    def test_max_objects_rejects_15001(self):
        """GH-547: max_objects > 15000 is rejected."""
        with pytest.raises(ValidationError):
            CZMLGenerateRequest(norad_ids=[25544], max_objects=15001)

    def test_max_objects_accepts_10000(self):
        """GH-547: former limit 10000 still valid."""
        req = CZMLGenerateRequest(norad_ids=[25544], max_objects=10000)
        assert req.max_objects == 10000


# -- GroundTrackParams --------------------------------------------------------


class TestGroundTrackParams:
    def test_defaults(self):
        gt = GroundTrackParams()
        assert gt.duration_minutes == 90
        assert gt.step_seconds == 60


# -- VisibilityParams ---------------------------------------------------------


class TestVisibilityParams:
    def test_valid(self):
        vp = VisibilityParams(observer_lat=48.86, observer_lon=2.35)
        assert vp.observer_lat == 48.86

    def test_lat_bounds(self):
        with pytest.raises(ValidationError):
            VisibilityParams(observer_lat=91, observer_lon=0)

    def test_lon_bounds(self):
        with pytest.raises(ValidationError):
            VisibilityParams(observer_lat=0, observer_lon=181)

    def test_lon_negative_bound(self):
        with pytest.raises(ValidationError):
            VisibilityParams(observer_lat=0, observer_lon=-181)


# -- Response schemas ---------------------------------------------------------


class TestSavedViewResponse:
    def test_from_dict(self):
        data = {
            "id": uuid.uuid4(),
            "user_id": uuid.uuid4(),
            "name": "Test",
            "camera_position": {"longitude": 0, "latitude": 0, "height": 1000},
            "is_default": False,
            "created_at": datetime.now(UTC),
        }
        resp = SavedViewResponse.model_validate(data)
        assert resp.name == "Test"


class TestTrackedObjectResponse:
    def test_from_dict(self):
        data = {
            "id": uuid.uuid4(),
            "user_id": uuid.uuid4(),
            "norad_id": 25544,
            "is_favorite": False,
            "created_at": datetime.now(UTC),
        }
        resp = TrackedObjectResponse.model_validate(data)
        assert resp.norad_id == 25544


class TestCZMLResponse:
    def test_from_dict(self):
        resp = CZMLResponse(czml=[{"id": "document"}], object_count=0)
        assert resp.object_count == 0

    def test_warnings_default_empty(self):
        resp = CZMLResponse(czml=[{"id": "document"}], object_count=0)
        assert resp.warnings == []

    def test_warnings_populated(self):
        resp = CZMLResponse(
            czml=[{"id": "document"}],
            object_count=3,
            warnings=["2/5 satellites failed propagation"],
        )
        assert len(resp.warnings) == 1
        assert "2/5" in resp.warnings[0]

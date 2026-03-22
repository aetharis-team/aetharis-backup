"""Tests for astronomical Factory Boy factories."""

from __future__ import annotations

import pytest

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.spacetrack import SpaceObject
from backend.tests.factories.astronomical import (
    GpResponseFactory,
    SatelliteFactory,
    SpaceObjectFactory,
)

pytestmark = pytest.mark.unit


class TestSpaceObjectFactory:
    def test_creates_valid_instance(self):
        obj = SpaceObjectFactory()
        assert isinstance(obj, SpaceObject)
        assert obj.norad_id > 0
        assert obj.name.startswith("OBJECT-")

    def test_has_omm_fields(self):
        obj = SpaceObjectFactory()
        assert isinstance(obj.omm, dict)
        assert "MEAN_MOTION" in obj.omm
        assert "ECCENTRICITY" in obj.omm

    def test_unique_ids(self):
        objs = SpaceObjectFactory.create_batch(5)
        ids = {o.norad_id for o in objs}
        assert len(ids) == 5


class TestSatelliteFactory:
    def test_creates_valid_instance(self):
        sat = SatelliteFactory()
        assert isinstance(sat, Satellite)
        assert sat.norad_id > 0
        assert sat.name.startswith("SAT-")

    def test_has_omm_fields(self):
        sat = SatelliteFactory()
        assert isinstance(sat.omm, dict)
        assert "MEAN_MOTION" in sat.omm
        assert "INCLINATION" in sat.omm

    def test_unique_ids(self):
        sats = SatelliteFactory.create_batch(5)
        ids = {s.norad_id for s in sats}
        assert len(ids) == 5


class TestGpResponseFactory:
    def test_creates_valid_dict(self):
        gp = GpResponseFactory()
        assert isinstance(gp, dict)
        assert "NORAD_CAT_ID" in gp
        assert "MEAN_MOTION" in gp
        assert "EPOCH" in gp

    def test_has_omm_required_fields(self):
        gp: dict = GpResponseFactory()  # type: ignore[assignment]
        assert "ECCENTRICITY" in gp
        assert "INCLINATION" in gp
        assert "CLASSIFICATION_TYPE" in gp

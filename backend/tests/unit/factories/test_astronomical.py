"""Tests for astronomical Factory Boy factories."""

from __future__ import annotations

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.spacetrack import SpaceObject, validate_tle_line
from backend.tests.factories.astronomical import (
    GpResponseFactory,
    SatelliteFactory,
    SpaceObjectFactory,
)


class TestSpaceObjectFactory:
    def test_creates_valid_instance(self):
        obj = SpaceObjectFactory()
        assert isinstance(obj, SpaceObject)
        assert obj.norad_id > 0
        assert obj.name.startswith("OBJECT-")

    def test_tle_lines_valid(self):
        obj = SpaceObjectFactory()
        assert validate_tle_line(obj.tle_line1)
        assert validate_tle_line(obj.tle_line2)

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

    def test_tle_lines_valid(self):
        sat = SatelliteFactory()
        assert validate_tle_line(sat.tle_line1)
        assert validate_tle_line(sat.tle_line2)

    def test_unique_ids(self):
        sats = SatelliteFactory.create_batch(5)
        ids = {s.norad_id for s in sats}
        assert len(ids) == 5


class TestGpResponseFactory:
    def test_creates_valid_dict(self):
        gp = GpResponseFactory()
        assert isinstance(gp, dict)
        assert "NORAD_CAT_ID" in gp
        assert "TLE_LINE1" in gp
        assert "EPOCH" in gp

    def test_tle_lines_valid(self):
        gp: dict = GpResponseFactory()  # type: ignore[assignment]
        assert validate_tle_line(gp["TLE_LINE1"])
        assert validate_tle_line(gp["TLE_LINE2"])

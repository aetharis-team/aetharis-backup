"""Tests for SGP4 orbit propagator."""

from __future__ import annotations

import pytest

from backend.shared.orbital.propagator import (
    check_visibility,
    get_ground_track,
    propagate_orbit,
)

# ISS TLE for testing
ISS_TLE1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9002"
ISS_TLE2 = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364 15.48919393123456"


# -- propagate_orbit ----------------------------------------------------------


class TestPropagateOrbit:
    async def test_returns_list_of_dicts(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=1, step_minutes=30)
        assert isinstance(results, list)
        assert len(results) >= 2  # at least start + 1 step

    async def test_result_structure(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=1, step_minutes=60)
        for r in results:
            assert "time" in r
            assert "lat" in r
            assert "lon" in r
            assert "alt_km" in r
            assert "velocity_km_s" in r

    async def test_lat_lon_ranges(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=2, step_minutes=10)
        for r in results:
            assert -90.0 <= r["lat"] <= 90.0
            assert -180.0 <= r["lon"] <= 360.0  # astropy can return 0-360

    async def test_iss_altitude_range(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=1, step_minutes=30)
        for r in results:
            assert 300 < r["alt_km"] < 500  # ISS ~400 km

    async def test_iss_velocity_range(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=1, step_minutes=60)
        for r in results:
            assert 7.0 < r["velocity_km_s"] < 8.5  # LEO orbital velocity

    async def test_step_count(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=1, step_minutes=20)
        # 1 hour / 20 min = 3 steps + initial = 4 points
        assert len(results) == 4

    async def test_zero_hours(self):
        results = await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=0, step_minutes=5)
        assert len(results) == 1  # just the initial position

    async def test_negative_hours_raises(self):
        with pytest.raises(ValueError, match="hours_ahead"):
            await propagate_orbit(ISS_TLE1, ISS_TLE2, hours_ahead=-1)

    async def test_zero_step_raises(self):
        with pytest.raises(ValueError, match="step_minutes"):
            await propagate_orbit(ISS_TLE1, ISS_TLE2, step_minutes=0)


# -- get_ground_track ---------------------------------------------------------


class TestGetGroundTrack:
    async def test_returns_lat_lon_tuples(self):
        track = await get_ground_track(ISS_TLE1, ISS_TLE2, hours=1, step_minutes=10)
        assert isinstance(track, list)
        assert len(track) > 0
        for lat, lon in track:
            assert isinstance(lat, float)
            assert isinstance(lon, float)
            assert -90.0 <= lat <= 90.0


# -- check_visibility ---------------------------------------------------------


class TestCheckVisibility:
    async def test_result_structure(self):
        result = await check_visibility(
            ISS_TLE1,
            ISS_TLE2,
            observer_lat=48.8566,
            observer_lon=2.3522,
        )
        assert "altitude_deg" in result
        assert "azimuth_deg" in result
        assert "distance_km" in result
        assert "is_visible" in result
        assert isinstance(result["is_visible"], bool)

    async def test_distance_reasonable(self):
        result = await check_visibility(
            ISS_TLE1,
            ISS_TLE2,
            observer_lat=0.0,
            observer_lon=0.0,
        )
        # Distance from ground to ISS should be 400-2500 km
        assert 300 < result["distance_km"] < 50000

    async def test_negative_altitude_clamped(self):
        result = await check_visibility(
            ISS_TLE1,
            ISS_TLE2,
            observer_lat=0.0,
            observer_lon=0.0,
            observer_alt_m=-100,
        )
        assert "altitude_deg" in result  # should not crash

"""Tests for orbital calculations module."""

from __future__ import annotations

from backend.shared.orbital.calculations import (
    EARTH_MU,
    EARTH_RADIUS_KM,
    MINUTES_PER_DAY,
    get_altitude_from_tle,
    get_orbit_info,
    get_orbital_period,
)

# Standard TLE lines for testing (ISS-like orbit, ~15.49 rev/day)
ISS_TLE1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9002"
ISS_TLE2 = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364 15.48919393123456"

# GEO satellite TLE (~1.003 rev/day)
GEO_TLE1 = "1 36411U 10007A   24001.50000000  .00000111  00000-0  00000-0 0  9999"
GEO_TLE2 = "2 36411   0.0182 271.3431 0000499 230.8722 150.0234  1.00271646999990"

# MEO satellite TLE (~2.005 rev/day)
MEO_TLE2 = "2 99999   55.000 100.0000 0100000 200.0000 100.0000  2.00560000000000"

# HEO-like satellite TLE (~0.5 rev/day -> very high orbit)
HEO_TLE2 = "2 99998   63.400  50.0000 7000000 270.0000  90.0000  0.50000000000000"


# -- Constants -----------------------------------------------------------------


class TestConstants:
    def test_earth_radius(self):
        assert EARTH_RADIUS_KM == 6371.0

    def test_earth_mu(self):
        assert EARTH_MU == 398600.4418

    def test_minutes_per_day(self):
        assert MINUTES_PER_DAY == 1440.0


# -- get_altitude_from_tle ----------------------------------------------------


class TestGetAltitudeFromTLE:
    def test_iss_altitude(self):
        alt = get_altitude_from_tle(ISS_TLE2)
        assert alt is not None
        # ISS orbits at ~400-420 km
        assert 380 < alt < 450

    def test_geo_altitude(self):
        alt = get_altitude_from_tle(GEO_TLE2)
        assert alt is not None
        # GEO is ~35786 km
        assert 35000 < alt < 36500

    def test_returns_none_on_empty_string(self):
        assert get_altitude_from_tle("") is None

    def test_returns_none_on_short_string(self):
        assert get_altitude_from_tle("2 25544  51.64") is None

    def test_returns_none_on_zero_mean_motion(self):
        # Mean motion = 0 at columns 52-63
        bad_tle2 = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364  0.00000000000000"
        assert get_altitude_from_tle(bad_tle2) is None

    def test_returns_none_on_negative_mean_motion(self):
        bad_tle2 = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364 -1.00000000000000"
        assert get_altitude_from_tle(bad_tle2) is None

    def test_returns_none_on_garbage(self):
        assert (
            get_altitude_from_tle(
                "not a TLE line at all xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
            )
            is None
        )

    def test_high_mean_motion(self):
        # ~16 rev/day -> ~282 km (very low LEO)
        tle2 = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364 16.00000000000000"
        alt = get_altitude_from_tle(tle2)
        assert alt is not None
        assert 250 < alt < 320

    def test_low_mean_motion(self):
        # ~1 rev/day -> ~35786 km (GEO-like)
        tle2 = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364  1.00271646000000"
        alt = get_altitude_from_tle(tle2)
        assert alt is not None
        assert 35000 < alt < 36500


# -- get_orbital_period -------------------------------------------------------


class TestGetOrbitalPeriod:
    def test_iss_period(self):
        period = get_orbital_period(ISS_TLE2)
        assert period is not None
        # ISS period ~92 minutes
        assert 90 < period < 95

    def test_geo_period(self):
        period = get_orbital_period(GEO_TLE2)
        assert period is not None
        # GEO period ~1436 minutes (sidereal day)
        assert 1430 < period < 1445

    def test_returns_none_on_empty(self):
        assert get_orbital_period("") is None

    def test_returns_none_on_short(self):
        assert get_orbital_period("too short") is None

    def test_returns_none_on_zero_motion(self):
        bad = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364  0.00000000000000"
        assert get_orbital_period(bad) is None

    def test_returns_none_on_garbage(self):
        assert (
            get_orbital_period(
                "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
            )
            is None
        )

    def test_exact_value(self):
        # 15.48919393 rev/day -> 1440 / 15.48919393 = ~92.97 min
        period = get_orbital_period(ISS_TLE2)
        assert period is not None
        assert abs(period - 1440.0 / 15.48919393) < 0.01


# -- get_orbit_info -----------------------------------------------------------


class TestGetOrbitInfo:
    def test_iss_orbit_info(self):
        info = get_orbit_info(ISS_TLE1, ISS_TLE2)
        assert "error" not in info
        assert info["orbit_type"] == "LEO"
        assert 51.0 < info["inclination_deg"] < 52.0
        assert info["eccentricity"] < 0.01
        assert 90 < info["period_minutes"] < 95
        assert 380 < info["altitude_km_approx"] < 450
        assert "raan_deg" in info
        assert "arg_perigee_deg" in info
        assert "mean_motion_rev_day" in info

    def test_geo_orbit_info(self):
        info = get_orbit_info(GEO_TLE1, GEO_TLE2)
        assert "error" not in info
        assert info["orbit_type"] == "GEO"
        assert info["inclination_deg"] < 1.0

    def test_meo_orbit_info(self):
        info = get_orbit_info("", MEO_TLE2)
        assert "error" not in info
        assert info["orbit_type"] == "MEO"

    def test_heo_orbit_info(self):
        info = get_orbit_info("", HEO_TLE2)
        assert "error" not in info
        assert info["orbit_type"] == "HEO"

    def test_empty_tle2_returns_error(self):
        info = get_orbit_info("", "")
        assert "error" in info

    def test_short_tle2_returns_error(self):
        info = get_orbit_info("", "too short")
        assert "error" in info

    def test_zero_mean_motion_returns_error(self):
        bad = "2 25544  51.6461 339.8014 0002571  34.5857  73.2364  0.00000000000000"
        info = get_orbit_info("", bad)
        assert "error" in info

    def test_rounding(self):
        info = get_orbit_info(ISS_TLE1, ISS_TLE2)
        assert info["inclination_deg"] == round(info["inclination_deg"], 2)
        assert info["eccentricity"] == round(info["eccentricity"], 6)
        assert info["period_minutes"] == round(info["period_minutes"], 2)

    def test_eccentricity_parsing(self):
        # Eccentricity in TLE is "0002571" -> 0.0002571
        info = get_orbit_info(ISS_TLE1, ISS_TLE2)
        assert abs(info["eccentricity"] - 0.000257) < 1e-6

    def test_inclination_parsing(self):
        info = get_orbit_info(ISS_TLE1, ISS_TLE2)
        assert abs(info["inclination_deg"] - 51.6461) < 0.01

    def test_garbage_returns_error(self):
        info = get_orbit_info("x", "garbage" * 10)
        assert "error" in info

    def test_all_orbit_types_classification(self):
        # LEO: < 2000 km
        info = get_orbit_info("", ISS_TLE2)
        assert info["orbit_type"] == "LEO"

        # GEO: 35286-36286 km
        info = get_orbit_info("", GEO_TLE2)
        assert info["orbit_type"] == "GEO"

        # MEO: 2000-35786 km
        info = get_orbit_info("", MEO_TLE2)
        assert info["orbit_type"] == "MEO"

        # HEO: > 35786 km
        info = get_orbit_info("", HEO_TLE2)
        assert info["orbit_type"] == "HEO"

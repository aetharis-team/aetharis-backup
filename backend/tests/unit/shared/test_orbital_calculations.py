"""Tests for orbital calculations module."""

from __future__ import annotations

from typing import Any

import pytest

from backend.shared.orbital.calculations import (
    EARTH_MU,
    EARTH_RADIUS_KM,
    MINUTES_PER_DAY,
    detect_object_type,
    get_altitude,
    get_orbit_info,
    get_orbital_period,
)

pytestmark = pytest.mark.unit

# OMM dict equivalents for the old TLE test data

# ISS-like orbit (~15.49 rev/day, ~420km, incl 51.65)
ISS_OMM: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00",
    "MEAN_MOTION": 15.48919393,
    "ECCENTRICITY": 0.0002571,
    "INCLINATION": 51.6461,
    "RA_OF_ASC_NODE": 339.8014,
    "ARG_OF_PERICENTER": 34.5857,
    "MEAN_ANOMALY": 73.2364,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
}

# GEO satellite (~1.003 rev/day, ~35786km)
GEO_OMM: dict[str, Any] = {
    **ISS_OMM,
    "NORAD_CAT_ID": 36411,
    "MEAN_MOTION": 1.00271646,
    "ECCENTRICITY": 0.0000499,
    "INCLINATION": 0.0182,
    "RA_OF_ASC_NODE": 271.3431,
    "ARG_OF_PERICENTER": 230.8722,
    "MEAN_ANOMALY": 150.0234,
}

# MEO satellite (~2.005 rev/day)
MEO_OMM: dict[str, Any] = {
    **ISS_OMM,
    "NORAD_CAT_ID": 99999,
    "MEAN_MOTION": 2.0056,
    "ECCENTRICITY": 0.01,
    "INCLINATION": 55.0,
}

# HEO-like satellite (~0.5 rev/day -> very high orbit)
HEO_OMM: dict[str, Any] = {
    **ISS_OMM,
    "NORAD_CAT_ID": 99998,
    "MEAN_MOTION": 0.5,
    "ECCENTRICITY": 0.7,
    "INCLINATION": 63.4,
}


# -- Constants -----------------------------------------------------------------


class TestConstants:
    def test_earth_radius(self):
        assert EARTH_RADIUS_KM == 6371.0

    def test_earth_mu(self):
        assert EARTH_MU == 398600.4418

    def test_minutes_per_day(self):
        assert MINUTES_PER_DAY == 1440.0


# -- get_altitude --------------------------------------------------------------


class TestGetAltitude:
    def test_iss_altitude(self):
        alt = get_altitude(ISS_OMM)
        assert alt is not None
        # ISS orbits at ~400-420 km
        assert 380 < alt < 450

    def test_geo_altitude(self):
        alt = get_altitude(GEO_OMM)
        assert alt is not None
        # GEO is ~35786 km
        assert 35000 < alt < 36500

    def test_returns_none_on_empty_dict(self):
        assert get_altitude({}) is None

    def test_returns_none_on_missing_mean_motion(self):
        omm = dict(ISS_OMM)
        del omm["MEAN_MOTION"]
        assert get_altitude(omm) is None

    def test_returns_none_on_zero_mean_motion(self):
        omm = dict(ISS_OMM, MEAN_MOTION=0)
        assert get_altitude(omm) is None

    def test_returns_none_on_negative_mean_motion(self):
        omm = dict(ISS_OMM, MEAN_MOTION=-1.0)
        assert get_altitude(omm) is None

    def test_high_mean_motion(self):
        # ~16 rev/day -> ~282 km (very low LEO)
        omm = dict(ISS_OMM, MEAN_MOTION=16.0)
        alt = get_altitude(omm)
        assert alt is not None
        assert 250 < alt < 320

    def test_low_mean_motion(self):
        # ~1 rev/day -> ~35786 km (GEO-like)
        omm = dict(ISS_OMM, MEAN_MOTION=1.00271646)
        alt = get_altitude(omm)
        assert alt is not None
        assert 35000 < alt < 36500


# -- get_orbital_period -------------------------------------------------------


class TestGetOrbitalPeriod:
    def test_iss_period(self):
        period = get_orbital_period(ISS_OMM)
        assert period is not None
        # ISS period ~92 minutes
        assert 90 < period < 95

    def test_geo_period(self):
        period = get_orbital_period(GEO_OMM)
        assert period is not None
        # GEO period ~1436 minutes (sidereal day)
        assert 1430 < period < 1445

    def test_returns_none_on_empty_dict(self):
        assert get_orbital_period({}) is None

    def test_returns_none_on_missing_key(self):
        omm = dict(ISS_OMM)
        del omm["MEAN_MOTION"]
        assert get_orbital_period(omm) is None

    def test_returns_none_on_zero_motion(self):
        omm = dict(ISS_OMM, MEAN_MOTION=0)
        assert get_orbital_period(omm) is None

    def test_exact_value(self):
        # 15.48919393 rev/day -> 1440 / 15.48919393 = ~92.97 min
        period = get_orbital_period(ISS_OMM)
        assert period is not None
        assert abs(period - 1440.0 / 15.48919393) < 0.01


# -- get_orbit_info -----------------------------------------------------------


class TestGetOrbitInfo:
    def test_iss_orbit_info(self):
        info = get_orbit_info(ISS_OMM)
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
        info = get_orbit_info(GEO_OMM)
        assert "error" not in info
        assert info["orbit_type"] == "GEO"
        assert info["inclination_deg"] < 1.0

    def test_meo_orbit_info(self):
        info = get_orbit_info(MEO_OMM)
        assert "error" not in info
        assert info["orbit_type"] == "MEO"

    def test_heo_orbit_info(self):
        info = get_orbit_info(HEO_OMM)
        assert "error" not in info
        assert info["orbit_type"] == "HEO"

    def test_empty_dict_returns_error(self):
        info = get_orbit_info({})
        assert "error" in info

    def test_missing_field_returns_error(self):
        omm = dict(ISS_OMM)
        del omm["INCLINATION"]
        info = get_orbit_info(omm)
        assert "error" in info

    def test_zero_mean_motion_returns_error(self):
        omm = dict(ISS_OMM, MEAN_MOTION=0)
        info = get_orbit_info(omm)
        assert "error" in info

    def test_rounding(self):
        info = get_orbit_info(ISS_OMM)
        assert info["inclination_deg"] == round(info["inclination_deg"], 2)
        assert info["eccentricity"] == round(info["eccentricity"], 6)
        assert info["period_minutes"] == round(info["period_minutes"], 2)

    def test_eccentricity_value(self):
        info = get_orbit_info(ISS_OMM)
        assert abs(info["eccentricity"] - 0.000257) < 1e-6

    def test_inclination_value(self):
        info = get_orbit_info(ISS_OMM)
        assert abs(info["inclination_deg"] - 51.6461) < 0.01

    def test_all_orbit_types_classification(self):
        assert get_orbit_info(ISS_OMM)["orbit_type"] == "LEO"
        assert get_orbit_info(GEO_OMM)["orbit_type"] == "GEO"
        assert get_orbit_info(MEO_OMM)["orbit_type"] == "MEO"
        assert get_orbit_info(HEO_OMM)["orbit_type"] == "HEO"


# -- detect_object_type -------------------------------------------------------


class TestDetectObjectType:
    def test_debris(self):
        assert detect_object_type("COSMOS 2251 DEB") == "DEBRIS"

    def test_debris_case_insensitive(self):
        assert detect_object_type("cosmos 2251 deb") == "DEBRIS"

    def test_rocket_body(self):
        assert detect_object_type("CZ-2C R/B") == "ROCKET BODY"

    def test_rocket_body_case_insensitive(self):
        assert detect_object_type("falcon 9 r/b") == "ROCKET BODY"

    def test_payload_default(self):
        assert detect_object_type("ISS (ZARYA)") == "PAYLOAD"

    def test_payload_for_named_satellite(self):
        assert detect_object_type("STARLINK-1234") == "PAYLOAD"

    def test_empty_string(self):
        assert detect_object_type("") == "PAYLOAD"

    def test_debris_priority_over_rocket_body(self):
        assert detect_object_type("ATLAS 5 DEB R/B") == "DEBRIS"

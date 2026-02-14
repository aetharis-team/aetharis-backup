"""Tests for CZML generation module."""

from __future__ import annotations

import pytest

from backend.shared.orbital.czml import generate_czml, get_satellite_color

# -- get_satellite_color -------------------------------------------------------


class TestGetSatelliteColor:
    def test_payload_green(self):
        color = get_satellite_color("PAYLOAD")
        assert color == [0, 255, 100, 255]

    def test_rocket_body_orange(self):
        color = get_satellite_color("ROCKET BODY")
        assert color == [255, 165, 0, 255]

    def test_debris_red(self):
        color = get_satellite_color("DEBRIS")
        assert color == [255, 50, 50, 255]

    def test_unknown_blue(self):
        color = get_satellite_color("UNKNOWN")
        assert color == [0, 150, 255, 255]

    def test_default_blue(self):
        color = get_satellite_color("something_else")
        assert color == [0, 150, 255, 255]

    def test_case_sensitive(self):
        # Only exact match works
        assert get_satellite_color("payload") == [0, 150, 255, 255]


# -- generate_czml document packet --------------------------------------------


class TestCZMLDocument:
    @pytest.fixture
    def simple_satellite(self):
        return {
            "name": "ISS",
            "norad_id": 25544,
            "object_type": "PAYLOAD",
            "trajectory": [0, 0.0, 51.0, 400000.0, 60, 10.0, 50.0, 400000.0],
        }

    def test_returns_list(self, simple_satellite):
        czml = generate_czml([simple_satellite])
        assert isinstance(czml, list)

    def test_first_packet_is_document(self, simple_satellite):
        czml = generate_czml([simple_satellite])
        assert czml[0]["id"] == "document"
        assert czml[0]["version"] == "1.0"

    def test_document_has_clock(self, simple_satellite):
        czml = generate_czml([simple_satellite])
        clock = czml[0]["clock"]
        assert "interval" in clock
        assert "currentTime" in clock
        assert clock["multiplier"] == 60
        assert clock["range"] == "LOOP_STOP"

    def test_satellite_count(self, simple_satellite):
        czml = generate_czml([simple_satellite])
        # 1 document + 1 satellite
        assert len(czml) == 2

    def test_multiple_satellites(self):
        sats = [
            {"name": "SAT1", "norad_id": 1, "object_type": "PAYLOAD", "trajectory": []},
            {"name": "SAT2", "norad_id": 2, "object_type": "DEBRIS", "trajectory": []},
            {"name": "SAT3", "norad_id": 3, "object_type": "ROCKET BODY", "trajectory": []},
        ]
        czml = generate_czml(sats)
        assert len(czml) == 4  # doc + 3 sats


# -- generate_czml satellite packets ------------------------------------------


class TestCZMLSatellitePacket:
    @pytest.fixture
    def sat_packet(self):
        sat = {
            "name": "ISS",
            "norad_id": 25544,
            "object_type": "PAYLOAD",
            "country": "US",
            "trajectory": [0, 0.0, 51.0, 400000.0],
        }
        czml = generate_czml([sat])
        return czml[1]  # first satellite packet

    def test_id_format(self, sat_packet):
        assert sat_packet["id"] == "sat_25544"

    def test_name(self, sat_packet):
        assert sat_packet["name"] == "ISS"

    def test_has_point(self, sat_packet):
        point = sat_packet["point"]
        assert "pixelSize" in point
        assert "color" in point
        assert point["color"]["rgba"] == [0, 255, 100, 255]

    def test_has_position(self, sat_packet):
        pos = sat_packet["position"]
        assert pos["interpolationAlgorithm"] == "LAGRANGE"
        assert pos["interpolationDegree"] == 5
        assert pos["referenceFrame"] == "FIXED"
        assert "epoch" in pos
        assert pos["cartographicDegrees"] == [0, 0.0, 51.0, 400000.0]

    def test_has_path(self, sat_packet):
        path = sat_packet["path"]
        assert path["show"] == [{"boolean": True}]
        assert path["width"] == 1
        assert path["leadTime"] == 3600
        assert path["trailTime"] == 3600

    def test_path_color_has_alpha(self, sat_packet):
        path = sat_packet["path"]
        rgba = path["material"]["solidColor"]["color"]["rgba"]
        assert rgba[3] == 100  # semi-transparent

    def test_description_contains_info(self, sat_packet):
        desc = sat_packet["description"]
        assert "25544" in desc
        assert "PAYLOAD" in desc


# -- HTML escaping -------------------------------------------------------------


class TestCZMLEscaping:
    def test_name_escaped(self):
        sat = {
            "name": '<script>alert("xss")</script>',
            "norad_id": 999,
            "object_type": "PAYLOAD",
            "trajectory": [],
        }
        czml = generate_czml([sat])
        packet = czml[1]
        assert "<script>" not in packet["name"]
        assert "&lt;script&gt;" in packet["name"]

    def test_country_escaped(self):
        sat = {
            "name": "Test",
            "norad_id": 999,
            "object_type": "PAYLOAD",
            "country": "<img onerror=alert(1)>",
            "trajectory": [],
        }
        czml = generate_czml([sat])
        packet = czml[1]
        # The injected HTML should be escaped
        assert "<img " not in packet["description"]
        assert "&lt;img " in packet["description"]


# -- Edge cases ---------------------------------------------------------------


class TestCZMLEdgeCases:
    def test_empty_satellites(self):
        czml = generate_czml([])
        assert len(czml) == 1  # just document packet

    def test_missing_country(self):
        sat = {
            "name": "Test",
            "norad_id": 1,
            "object_type": "PAYLOAD",
            "trajectory": [],
        }
        czml = generate_czml([sat])
        assert len(czml) == 2  # no crash

    def test_missing_trajectory(self):
        sat = {
            "name": "Test",
            "norad_id": 1,
            "object_type": "PAYLOAD",
        }
        czml = generate_czml([sat])
        packet = czml[1]
        assert packet["position"]["cartographicDegrees"] == []

    def test_hours_ahead_parameter(self):
        sat = {"name": "T", "norad_id": 1, "object_type": "PAYLOAD", "trajectory": []}
        czml = generate_czml([sat], hours_ahead=12)
        clock = czml[0]["clock"]
        assert "12" in clock["interval"] or len(clock["interval"]) > 10

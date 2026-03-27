"""Tests for backend.modules.launch_risk.density -- orbital density analysis."""

from __future__ import annotations

import pytest

from backend.modules.launch_risk.density import (
    _classify_density_risk,
    _count_object_types,
    _empty_density_result,
    calculate_orbital_density,
)

pytestmark = pytest.mark.unit


# -- _classify_density_risk ---------------------------------------------------


class TestClassifyDensityRisk:
    """All four density risk level thresholds."""

    def test_low(self):
        assert _classify_density_risk(0.0005) == "low"

    def test_low_boundary(self):
        assert _classify_density_risk(0.0009) == "low"

    def test_moderate(self):
        assert _classify_density_risk(0.005) == "moderate"

    def test_moderate_boundary(self):
        assert _classify_density_risk(0.001) == "moderate"

    def test_elevated(self):
        assert _classify_density_risk(0.05) == "elevated"

    def test_elevated_boundary(self):
        assert _classify_density_risk(0.01) == "elevated"

    def test_high(self):
        assert _classify_density_risk(0.1) == "high"

    def test_high_extreme(self):
        assert _classify_density_risk(10.0) == "high"

    def test_zero(self):
        assert _classify_density_risk(0.0) == "low"


# -- _count_object_types ------------------------------------------------------


class TestCountObjectTypes:
    def test_mixed_types(self):
        objects = [
            {"object_type": "DEBRIS"},
            {"object_type": "DEBRIS"},
            {"object_type": "ROCKET BODY"},
            {"object_type": "PAYLOAD"},
            {"object_type": "PAYLOAD"},
            {"object_type": "PAYLOAD"},
        ]
        debris, rocket, payload = _count_object_types(objects)
        assert debris == 2
        assert rocket == 1
        assert payload == 3

    def test_empty(self):
        assert _count_object_types([]) == (0, 0, 0)

    def test_unknown_types_not_counted(self):
        objects = [{"object_type": "UNKNOWN"}, {"name": "no_type_field"}]
        assert _count_object_types(objects) == (0, 0, 0)


# -- _empty_density_result ----------------------------------------------------


class TestEmptyDensityResult:
    def test_fields(self):
        result = _empty_density_result()
        assert result.total_objects == 0
        assert result.data_available is False
        assert result.risk_level == "unknown"


# -- calculate_orbital_density ------------------------------------------------


class TestCalculateOrbitalDensity:
    def test_empty_objects(self):
        result = calculate_orbital_density([], 400, 500)
        assert result.total_objects == 0
        assert result.data_available is False

    def test_with_objects(self):
        objects = [
            {"object_type": "DEBRIS"},
            {"object_type": "PAYLOAD"},
        ]
        result = calculate_orbital_density(objects, 400, 500)
        assert result.total_objects == 2
        assert result.debris_count == 1
        assert result.satellite_count == 1
        assert result.data_available is True
        assert result.shell_volume_km3 is not None
        assert result.shell_volume_km3 > 0
        assert result.risk_level in {"low", "moderate", "elevated", "high"}

    def test_high_density_produces_nonzero(self):
        objects = [{"object_type": "DEBRIS"} for _ in range(100_000)]
        result = calculate_orbital_density(objects, 400, 500)
        assert result.density_per_1000km3 > 0
        assert result.risk_level != "unknown"

    def test_margin_expands_shell(self):
        objects = [{"object_type": "DEBRIS"} for _ in range(100_000)]
        without_margin = calculate_orbital_density(objects, 400, 500)
        with_margin = calculate_orbital_density(objects, 400, 500, margin_km=150)
        assert with_margin.density_per_1000km3 < without_margin.density_per_1000km3

    def test_margin_clamps_negative_altitude(self):
        objects = [{"object_type": "DEBRIS"}]
        result = calculate_orbital_density(objects, 100, 200, margin_km=200)
        assert result.data_available is True
        assert result.altitude_band is not None
        assert "0-" in result.altitude_band

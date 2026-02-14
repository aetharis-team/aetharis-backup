"""Tests for launch_risk formula definitions."""

from backend.modules.launch_risk.formulas import FORMULAS, FormulaDefinition


class TestFormulaStructure:
    """Formula dataclass integrity."""

    def test_formulas_not_empty(self):
        assert len(FORMULAS) > 0

    def test_all_are_formula_definitions(self):
        for f in FORMULAS:
            assert isinstance(f, FormulaDefinition)

    def test_keys_unique(self):
        keys = [f.key for f in FORMULAS]
        assert len(keys) == len(set(keys))

    def test_keys_prefixed(self):
        for f in FORMULAS:
            assert f.key.startswith("launch_risk."), f"{f.key} missing prefix"

    def test_has_name_and_description(self):
        for f in FORMULAS:
            assert f.name, f"{f.key} missing name"
            assert f.description, f"{f.key} missing description"

    def test_has_expression(self):
        for f in FORMULAS:
            assert f.expression, f"{f.key} missing expression"

    def test_coefficients_are_dicts(self):
        for f in FORMULAS:
            assert isinstance(f.coefficients, dict), f"{f.key} coefficients not dict"


class TestSpecificFormulas:
    """Verify specific formula coefficients."""

    def _get(self, key: str) -> FormulaDefinition:
        for f in FORMULAS:
            if f.key == key:
                return f
        raise AssertionError(f"Formula {key} not found")

    def test_debris_density_scale(self):
        f = self._get("launch_risk.debris_density_scale")
        assert f.coefficients["k"] == 2500
        assert f.coefficients["max"] == 25

    def test_collision_prob_log(self):
        f = self._get("launch_risk.collision_prob_scale_log")
        assert f.coefficients["floor"] == 1e-10
        assert f.coefficients["max"] == 30
        assert f.source  # Must have attribution

    def test_risk_level_thresholds(self):
        f = self._get("launch_risk.risk_level_thresholds")
        c = f.coefficients
        assert c["low"] == 20
        assert c["medium"] == 40
        assert c["high"] == 60

    def test_earth_constants(self):
        f = self._get("launch_risk.earth_constants")
        assert f.coefficients["R"] == 6371.0
        assert f.coefficients["mu"] == 398600.4418

    def test_temporal_factor(self):
        f = self._get("launch_risk.temporal_factor")
        assert f.coefficients["day"] == 6
        assert f.coefficients["night"] == 3

    def test_conjunction_threshold(self):
        f = self._get("launch_risk.conjunction_threshold_km")
        assert f.coefficients["threshold"] == 20.0

    def test_trajectory_points(self):
        f = self._get("launch_risk.trajectory_points")
        assert f.coefficients["num_points"] == 30
        assert f.coefficients["downrange_km"] == 500

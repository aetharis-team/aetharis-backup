"""Tests for launch_risk formula definitions.

Migrated from FORMULAS (dead code, module-local) to SEED_FORMULAS
(shared/formula_seed.py), the single source of truth for production.
"""

from backend.shared.formula_seed import SEED_FORMULAS

LR_FORMULAS = [f for f in SEED_FORMULAS if f.get("module") == "launch_risk"]


def _get(key: str) -> dict:
    for f in LR_FORMULAS:
        if f["key"] == key:
            return f
    raise AssertionError(f"Formula {key} not found")


class TestFormulaStructure:
    """Formula dataclass integrity."""

    def test_formulas_not_empty(self):
        assert len(LR_FORMULAS) > 0

    def test_all_are_dicts(self):
        for f in LR_FORMULAS:
            assert isinstance(f, dict)

    def test_keys_unique(self):
        keys = [f["key"] for f in LR_FORMULAS]
        assert len(keys) == len(set(keys))

    def test_keys_prefixed(self):
        for f in LR_FORMULAS:
            assert f["key"].startswith("launch_risk."), f"{f['key']} missing prefix"

    def test_has_name_and_description(self):
        for f in LR_FORMULAS:
            assert f.get("name"), f"{f['key']} missing name"
            assert f.get("description"), f"{f['key']} missing description"

    def test_has_expression(self):
        for f in LR_FORMULAS:
            assert f.get("expression"), f"{f['key']} missing expression"

    def test_parameters_are_dicts(self):
        for f in LR_FORMULAS:
            assert isinstance(f.get("parameters", {}), dict), f"{f['key']} parameters not dict"


class TestSpecificFormulas:
    """Verify specific formula coefficients."""

    def test_debris_density_scale(self):
        p = _get("launch_risk.debris_density_scale")["parameters"]
        assert p["k"]["default"] == 10000
        assert p["max_score"]["default"] == 25

    def test_collision_prob_log(self):
        f = _get("launch_risk.collision_prob_scale_log")
        p = f["parameters"]
        assert p["floor"]["default"] == 1e-10
        assert p["max_score"]["default"] == 30
        assert f.get("source")  # Must have attribution

    def test_risk_level_thresholds(self):
        p = _get("launch_risk.risk_level_thresholds")["parameters"]
        assert p["low"]["default"] == 20
        assert p["medium"]["default"] == 40
        assert p["high"]["default"] == 60

    def test_earth_constants(self):
        p = _get("launch_risk.earth_constants")["parameters"]
        assert p["R"]["default"] == 6371.0
        assert p["mu"]["default"] == 398600.4418

    def test_temporal_factor(self):
        p = _get("launch_risk.temporal_factor")["parameters"]
        assert p["day"]["default"] == 6
        assert p["night"]["default"] == 3

    def test_conjunction_threshold(self):
        p = _get("launch_risk.conjunction_threshold_km")["parameters"]
        assert p["threshold"]["default"] == 20.0

    def test_trajectory_points(self):
        p = _get("launch_risk.trajectory_points")["parameters"]
        assert p["num_points"]["default"] == 30
        assert p["downrange_km"]["default"] == 500

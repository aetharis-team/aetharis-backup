"""Tests for formula definitions -- coefficients, validity, completeness.

Migrated from FORMULAS (dead code, module-local) to SEED_FORMULAS
(shared/formula_seed.py), the single source of truth for production.
"""

from backend.shared.formula_seed import SEED_FORMULAS

COSMIC_FORMULAS = [f for f in SEED_FORMULAS if f.get("module") == "cosmic_queries"]


def _get(key: str) -> dict:
    for f in COSMIC_FORMULAS:
        if f["key"] == key:
            return f
    raise AssertionError(f"Formula {key} not found")


class TestFormulaDefinitions:
    def test_formulas_not_empty(self):
        assert len(COSMIC_FORMULAS) > 0

    def test_all_have_required_fields(self):
        for f in COSMIC_FORMULAS:
            assert f["key"]
            assert f["name"]
            assert f["expression"]

    def test_unique_keys(self):
        keys = [f["key"] for f in COSMIC_FORMULAS]
        assert len(keys) == len(set(keys))


class TestGaiaSDSSCoefficients:
    def test_gaia_sdss_formula_exists(self):
        assert _get("cosmic_queries.gaia_sdss_photometric") is not None

    def test_gaia_sdss_coefficients(self):
        """EDR3 Table 5.6 coefficients."""
        p = _get("cosmic_queries.gaia_sdss_photometric")["parameters"]
        assert p["c0"]["default"] == 0.2199
        assert p["c1"]["default"] == -0.6365
        assert p["c2"]["default"] == -0.1548
        assert p["c3"]["default"] == 0.0064
        assert p["rms"]["default"] == 0.0745

    def test_gaia_sdss_validity(self):
        f = _get("cosmic_queries.gaia_sdss_photometric")
        assert f["validity_range_min"] == 0.3
        assert f["validity_range_max"] == 3.0


class TestGaia2MASSCoefficients:
    def test_gaia_2mass_formula_exists(self):
        assert _get("cosmic_queries.gaia_2mass_photometric") is not None

    def test_gaia_2mass_coefficients(self):
        """EDR3 Table 5.7 coefficients."""
        p = _get("cosmic_queries.gaia_2mass_photometric")["parameters"]
        assert p["c0"]["default"] == -0.0981
        assert p["c1"]["default"] == 2.089
        assert p["c2"]["default"] == -0.1579
        assert p["rms"]["default"] == 0.0855

    def test_gaia_2mass_validity(self):
        f = _get("cosmic_queries.gaia_2mass_photometric")
        assert f["validity_range_min"] == -0.5
        assert f["validity_range_max"] == 2.5


class TestAnomalyWeights:
    def test_weights_exist(self):
        assert _get("cosmic_queries.anomaly_score_weights") is not None

    def test_weights_sum_to_100(self):
        f = _get("cosmic_queries.anomaly_score_weights")
        total = sum(p["default"] for p in f["parameters"].values())
        assert total == 100


class TestSeverityThresholds:
    def test_thresholds_exist(self):
        f = _get("cosmic_queries.sigma_severity_thresholds")
        assert f is not None
        assert f["parameters"]["high"]["default"] >= 5
        assert f["parameters"]["medium"]["default"] >= 3


class TestColorRangeLimits:
    def test_color_limits_exist(self):
        f = _get("cosmic_queries.color_range_limits")
        assert f is not None
        assert f["parameters"]["bp_rp_min"]["default"] == -0.5
        assert f["parameters"]["bp_rp_max"]["default"] == 5.0


class TestExpressionEvaluable:
    def test_expressions_are_strings(self):
        for f in COSMIC_FORMULAS:
            assert isinstance(f["expression"], str)
            assert len(f["expression"]) > 0

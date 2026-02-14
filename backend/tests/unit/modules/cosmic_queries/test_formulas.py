"""Tests for formula definitions -- coefficients, validity, completeness."""

import pytest

from backend.modules.cosmic_queries.formulas import FORMULAS, FormulaDefinition


class TestFormulaDefinitions:
    def test_formulas_not_empty(self):
        assert len(FORMULAS) > 0

    def test_all_have_required_fields(self):
        for f in FORMULAS:
            assert isinstance(f, FormulaDefinition)
            assert f.key
            assert f.name
            assert f.expression

    def test_unique_keys(self):
        keys = [f.key for f in FORMULAS]
        assert len(keys) == len(set(keys))


class TestGaiaSDSSCoefficients:
    def test_gaia_sdss_formula_exists(self):
        f = _get_formula("cosmic_queries.gaia_sdss_photometric")
        assert f is not None

    def test_gaia_sdss_coefficients(self):
        """EDR3 Table 5.6 coefficients."""
        f = _get_formula("cosmic_queries.gaia_sdss_photometric")
        assert f.coefficients["c0"] == 0.2199
        assert f.coefficients["c1"] == -0.6365
        assert f.coefficients["c2"] == -0.1548
        assert f.coefficients["c3"] == 0.0064
        assert f.coefficients["rms"] == 0.0745

    def test_gaia_sdss_validity(self):
        f = _get_formula("cosmic_queries.gaia_sdss_photometric")
        assert f.validity_range == (0.3, 3.0)


class TestGaia2MASSCoefficients:
    def test_gaia_2mass_formula_exists(self):
        f = _get_formula("cosmic_queries.gaia_2mass_photometric")
        assert f is not None

    def test_gaia_2mass_coefficients(self):
        """EDR3 Table 5.7 coefficients."""
        f = _get_formula("cosmic_queries.gaia_2mass_photometric")
        assert f.coefficients["c0"] == -0.0981
        assert f.coefficients["c1"] == 2.089
        assert f.coefficients["c2"] == -0.1579
        assert f.coefficients["rms"] == 0.0855

    def test_gaia_2mass_validity(self):
        f = _get_formula("cosmic_queries.gaia_2mass_photometric")
        assert f.validity_range == (-0.5, 2.5)


class TestAnomalyWeights:
    def test_weights_exist(self):
        f = _get_formula("cosmic_queries.anomaly_score_weights")
        assert f is not None

    def test_weights_sum_to_100(self):
        f = _get_formula("cosmic_queries.anomaly_score_weights")
        total = sum(f.coefficients.values())
        assert total == 100


class TestSeverityThresholds:
    def test_thresholds_exist(self):
        f = _get_formula("cosmic_queries.sigma_severity_thresholds")
        assert f is not None
        assert f.coefficients["high"] >= 5
        assert f.coefficients["medium"] >= 3


class TestColorRangeLimits:
    def test_color_limits_exist(self):
        f = _get_formula("cosmic_queries.color_range_limits")
        assert f is not None
        assert f.coefficients["bp_rp_min"] == -0.5
        assert f.coefficients["bp_rp_max"] == 5.0


class TestExpressionEvaluable:
    def test_expressions_are_strings(self):
        for f in FORMULAS:
            assert isinstance(f.expression, str)
            assert len(f.expression) > 0


def _get_formula(key: str) -> FormulaDefinition | None:
    for f in FORMULAS:
        if f.key == key:
            return f
    return None

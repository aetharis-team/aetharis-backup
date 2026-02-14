"""Tests for discovery_engine formula definitions."""

from backend.modules.cosmic_queries.formulas import FormulaDefinition
from backend.modules.discovery_engine.formulas import FORMULAS


class TestFormulaDefinitions:
    """Formula structure and content."""

    def test_six_formulas_defined(self):
        assert len(FORMULAS) == 6

    def test_all_are_formula_definition(self):
        for f in FORMULAS:
            assert isinstance(f, FormulaDefinition)

    def test_keys_unique(self):
        keys = [f.key for f in FORMULAS]
        assert len(keys) == len(set(keys))

    def test_keys_prefixed(self):
        for f in FORMULAS:
            assert f.key.startswith("discovery_engine.")

    def test_white_dwarf_coefficients(self):
        wd = next(f for f in FORMULAS if "white_dwarf" in f.key)
        assert wd.coefficients["parallax_min"] == 20
        assert wd.coefficients["bp_rp_max"] == 0.5
        assert wd.coefficients["g_mag_min"] == 10

    def test_color_outliers_range(self):
        co = next(f for f in FORMULAS if "color_outliers" in f.key)
        assert co.coefficients["bp_rp_range"] == [-0.5, 5.0]

    def test_all_have_expressions(self):
        for f in FORMULAS:
            assert f.expression
            assert f.name
            assert f.description

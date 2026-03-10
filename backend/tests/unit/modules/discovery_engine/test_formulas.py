"""Tests for discovery_engine formula definitions.

Migrated from FORMULAS (dead code, module-local) to SEED_FORMULAS
(shared/formula_seed.py), the single source of truth for production.
"""

from backend.shared.formula_seed import SEED_FORMULAS

DE_FORMULAS = [f for f in SEED_FORMULAS if f.get("module") == "discovery_engine"]


def _get(key: str) -> dict:
    for f in DE_FORMULAS:
        if f["key"] == key:
            return f
    raise AssertionError(f"Formula {key} not found")


class TestFormulaDefinitions:
    """Formula structure and content."""

    def test_six_formulas_defined(self):
        assert len(DE_FORMULAS) == 7  # 6 preset rules + 1 poi_score_components

    def test_all_are_dicts(self):
        for f in DE_FORMULAS:
            assert isinstance(f, dict)

    def test_keys_unique(self):
        keys = [f["key"] for f in DE_FORMULAS]
        assert len(keys) == len(set(keys))

    def test_keys_prefixed(self):
        for f in DE_FORMULAS:
            assert f["key"].startswith("discovery_engine.")

    def test_white_dwarf_coefficients(self):
        wd = _get("discovery_engine.white_dwarf_hunt")
        p = wd["parameters"]
        assert p["parallax_min"]["default"] == 20
        assert p["bp_rp_max"]["default"] == 0.5
        assert p["g_mag_min"]["default"] == 10

    def test_color_outliers_range(self):
        co = _get("discovery_engine.color_outliers")
        p = co["parameters"]
        assert p["bp_rp_min"]["default"] == -0.5
        assert p["bp_rp_max"]["default"] == 5.0

    def test_all_have_expressions(self):
        for f in DE_FORMULAS:
            assert f["expression"]
            assert f["name"]
            assert f["description"]

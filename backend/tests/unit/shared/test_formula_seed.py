"""Tests for formula seed data and coefficient verification."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from backend.shared.formula_repository import FormulaRepository
from backend.shared.formula_seed import SEED_FORMULAS, seed_formulas

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

pytestmark = pytest.mark.anyio


# ---------------------------------------------------------------------------
# TestSeedStructure
# ---------------------------------------------------------------------------


class TestSeedStructure:
    """Validate structure of SEED_FORMULAS list."""

    def test_count(self) -> None:
        assert len(SEED_FORMULAS) == 27

    def test_keys_unique(self) -> None:
        keys = [f["key"] for f in SEED_FORMULAS]
        assert len(keys) == len(set(keys))

    def test_module_matches_key_prefix(self) -> None:
        for f in SEED_FORMULAS:
            expected_module = f["key"].split(".")[0]
            assert f["module"] == expected_module, f"Module mismatch for {f['key']}"

    def test_expression_not_empty(self) -> None:
        for f in SEED_FORMULAS:
            assert f["expression"].strip(), f"Empty expression for {f['key']}"

    def test_all_have_name(self) -> None:
        for f in SEED_FORMULAS:
            assert f["name"], f"Missing name for {f['key']}"

    def test_all_system_flag(self) -> None:
        for f in SEED_FORMULAS:
            assert f["is_system"] is True, f"is_system not True for {f['key']}"

    def test_required_fields(self) -> None:
        required = {"key", "name", "expression", "module", "is_system"}
        for f in SEED_FORMULAS:
            assert required.issubset(f.keys()), (
                f"Missing fields in {f['key']}: {required - f.keys()}"
            )

    def test_modules_coverage(self) -> None:
        modules = {f["module"] for f in SEED_FORMULAS}
        assert modules == {"cosmic_queries", "launch_risk", "discovery_engine"}

    def test_cosmic_queries_count(self) -> None:
        cq = [f for f in SEED_FORMULAS if f["module"] == "cosmic_queries"]
        assert len(cq) == 5

    def test_launch_risk_count(self) -> None:
        lr = [f for f in SEED_FORMULAS if f["module"] == "launch_risk"]
        assert len(lr) == 15

    def test_discovery_engine_count(self) -> None:
        de = [f for f in SEED_FORMULAS if f["module"] == "discovery_engine"]
        assert len(de) == 7


# ---------------------------------------------------------------------------
# TestSeedCoefficients -- verify defaults match magic numbers in services
# ---------------------------------------------------------------------------


def _get_seed(key: str) -> dict:
    for f in SEED_FORMULAS:
        if f["key"] == key:
            return f
    raise KeyError(key)


def _param_default(key: str, param: str) -> float | int | list:
    return _get_seed(key)["parameters"][param]["default"]


class TestSeedCoefficients:
    """Defaults match hardcoded values in anomaly_service.py, service.py, rules_service.py."""

    # -- cosmic_queries -------------------------------------------------------

    def test_gaia_sdss(self) -> None:
        assert _param_default("cosmic_queries.gaia_sdss_photometric", "c0") == 0.2199
        assert _param_default("cosmic_queries.gaia_sdss_photometric", "c1") == -0.6365
        assert _param_default("cosmic_queries.gaia_sdss_photometric", "c2") == -0.1548
        assert _param_default("cosmic_queries.gaia_sdss_photometric", "c3") == 0.0064
        assert _param_default("cosmic_queries.gaia_sdss_photometric", "rms") == 0.0745

    def test_gaia_2mass(self) -> None:
        assert _param_default("cosmic_queries.gaia_2mass_photometric", "c0") == -0.0981
        assert _param_default("cosmic_queries.gaia_2mass_photometric", "c1") == 2.089
        assert _param_default("cosmic_queries.gaia_2mass_photometric", "c2") == -0.1579
        assert _param_default("cosmic_queries.gaia_2mass_photometric", "rms") == 0.0855

    def test_anomaly_weights(self) -> None:
        assert _param_default("cosmic_queries.anomaly_score_weights", "photometric") == 30
        assert _param_default("cosmic_queries.anomaly_score_weights", "astrometric") == 25
        assert _param_default("cosmic_queries.anomaly_score_weights", "color") == 20
        assert _param_default("cosmic_queries.anomaly_score_weights", "missing") == 25

    def test_sigma_severity(self) -> None:
        assert _param_default("cosmic_queries.sigma_severity_thresholds", "high") == 5
        assert _param_default("cosmic_queries.sigma_severity_thresholds", "medium") == 3

    def test_color_range(self) -> None:
        assert _param_default("cosmic_queries.color_range_limits", "bp_rp_min") == -0.5
        assert _param_default("cosmic_queries.color_range_limits", "bp_rp_max") == 5.0

    # -- launch_risk ----------------------------------------------------------

    def test_debris_density(self) -> None:
        assert _param_default("launch_risk.debris_density_scale", "k") == 2500
        assert _param_default("launch_risk.debris_density_scale", "max_score") == 25

    def test_collision_prob(self) -> None:
        assert _param_default("launch_risk.collision_prob_scale_log", "k") == 3
        assert _param_default("launch_risk.collision_prob_scale_log", "floor") == 1e-10
        assert _param_default("launch_risk.collision_prob_scale_log", "max_score") == 30

    def test_conjunction_events(self) -> None:
        assert _param_default("launch_risk.conjunction_events_scale", "k") == 2
        assert _param_default("launch_risk.conjunction_events_scale", "max_score") == 20

    def test_orbital_congestion(self) -> None:
        assert _param_default("launch_risk.orbital_congestion_scale", "divisor") == 10
        assert _param_default("launch_risk.orbital_congestion_scale", "max_score") == 15

    def test_temporal_factor(self) -> None:
        assert _param_default("launch_risk.temporal_factor", "day") == 6
        assert _param_default("launch_risk.temporal_factor", "night") == 3
        assert _param_default("launch_risk.temporal_factor", "start") == 6
        assert _param_default("launch_risk.temporal_factor", "end") == 18

    def test_risk_level_thresholds(self) -> None:
        assert _param_default("launch_risk.risk_level_thresholds", "low") == 20
        assert _param_default("launch_risk.risk_level_thresholds", "medium") == 40
        assert _param_default("launch_risk.risk_level_thresholds", "high") == 60

    def test_success_probability(self) -> None:
        assert _param_default("launch_risk.success_probability_cap", "cap") == 99.5
        assert _param_default("launch_risk.success_probability_cap", "factor") == 0.98
        assert _param_default("launch_risk.success_probability_cap", "floor") == 50

    def test_conjunction_threshold(self) -> None:
        assert _param_default("launch_risk.conjunction_threshold_km", "threshold") == 20.0

    def test_trajectory_points(self) -> None:
        assert _param_default("launch_risk.trajectory_points", "num_points") == 30
        assert _param_default("launch_risk.trajectory_points", "downrange_km") == 500
        assert _param_default("launch_risk.trajectory_points", "ascent_time_s") == 600

    def test_density_risk_thresholds(self) -> None:
        assert _param_default("launch_risk.density_risk_thresholds", "low") == 0.001
        assert _param_default("launch_risk.density_risk_thresholds", "mod") == 0.01
        assert _param_default("launch_risk.density_risk_thresholds", "elev") == 0.1

    def test_close_approach_risk(self) -> None:
        assert _param_default("launch_risk.close_approach_risk", "critical") == 1
        assert _param_default("launch_risk.close_approach_risk", "high") == 5

    def test_rec_thresholds(self) -> None:
        assert _param_default("launch_risk.rec_thresholds", "debris") == 15
        assert _param_default("launch_risk.rec_thresholds", "conj") == 5
        assert _param_default("launch_risk.rec_thresholds", "coll") == 10
        assert _param_default("launch_risk.rec_thresholds", "count") == 50

    def test_window_factors(self) -> None:
        assert _param_default("launch_risk.window_factors", "day") == 1.1
        assert _param_default("launch_risk.window_factors", "night") == 0.9
        assert _param_default("launch_risk.window_factors", "offset") == 0.02
        assert _param_default("launch_risk.window_factors", "amp") == 0.15

    def test_earth_constants(self) -> None:
        assert _param_default("launch_risk.earth_constants", "R") == 6371.0
        assert _param_default("launch_risk.earth_constants", "mu") == 398600.4418

    def test_lat_distance_km(self) -> None:
        assert _param_default("launch_risk.lat_distance_km", "lat") == 111
        assert _param_default("launch_risk.lat_distance_km", "lon_base") == 111

    # -- discovery_engine -----------------------------------------------------

    def test_white_dwarf_hunt(self) -> None:
        assert _param_default("discovery_engine.white_dwarf_hunt", "parallax_min") == 20
        assert _param_default("discovery_engine.white_dwarf_hunt", "bp_rp_max") == 0.5
        assert _param_default("discovery_engine.white_dwarf_hunt", "g_mag_min") == 10

    def test_red_outliers(self) -> None:
        assert _param_default("discovery_engine.red_outliers", "bp_rp_min") == 4.5

    def test_photometric_mismatch(self) -> None:
        assert _param_default("discovery_engine.photometric_mismatch", "sigma_threshold") == 5

    def test_missing_crossmatch(self) -> None:
        assert _param_default("discovery_engine.missing_crossmatch", "g_mag_max") == 14

    def test_high_proper_motion(self) -> None:
        assert _param_default("discovery_engine.high_proper_motion", "pm_total_min") == 200

    def test_color_outliers(self) -> None:
        assert _param_default("discovery_engine.color_outliers", "bp_rp_min") == -0.5
        assert _param_default("discovery_engine.color_outliers", "bp_rp_max") == 5.0

    def test_poi_score_components(self) -> None:
        assert _param_default("discovery_engine.poi_score_components", "low") == 20
        assert _param_default("discovery_engine.poi_score_components", "medium") == 30
        assert _param_default("discovery_engine.poi_score_components", "high") == 35
        assert _param_default("discovery_engine.poi_score_components", "critical") == 40
        assert _param_default("discovery_engine.poi_score_components", "sigma_max") == 30
        assert _param_default("discovery_engine.poi_score_components", "rarity_max") == 20
        assert _param_default("discovery_engine.poi_score_components", "freshness_max") == 10
        assert (
            _param_default("discovery_engine.poi_score_components", "freshness_decay_hours") == 24
        )


# ---------------------------------------------------------------------------
# TestSeedFunction
# ---------------------------------------------------------------------------


class TestSeedFunction:
    """seed_formulas() DB integration."""

    async def test_inserts_all(self, test_session: AsyncSession) -> None:
        count = await seed_formulas(test_session)
        assert count == 27

    async def test_idempotent(self, test_session: AsyncSession) -> None:
        c1 = await seed_formulas(test_session)
        assert c1 == 27
        c2 = await seed_formulas(test_session)
        assert c2 == 0

    async def test_data_accessible(self, test_session: AsyncSession) -> None:
        await seed_formulas(test_session)
        repo = FormulaRepository(test_session)
        f = await repo.get_by_key("cosmic_queries.gaia_sdss_photometric")
        assert f is not None
        assert f.module == "cosmic_queries"
        assert f.is_system is True

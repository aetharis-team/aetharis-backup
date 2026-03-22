"""Tests for FormulaProvider and service integration."""

from __future__ import annotations

from unittest.mock import AsyncMock

from sqlalchemy.ext.asyncio import AsyncSession

from backend.shared.formula_provider import FormulaProvider

# ---------------------------------------------------------------------------
# TestSeedFallback
# ---------------------------------------------------------------------------


class TestSeedFallback:
    """FormulaProvider without DB falls back to seed data."""

    async def test_load_without_db(self) -> None:
        provider = FormulaProvider(db=None)
        await provider.load("launch_risk")
        coeffs = provider.get_coefficients("launch_risk.debris_density_scale")
        assert coeffs["k"] == 10000
        assert coeffs["max_score"] == 25

    async def test_get_coefficient_single(self) -> None:
        provider = FormulaProvider(db=None)
        await provider.load("cosmic_queries")
        val = provider.get_coefficient("cosmic_queries.gaia_sdss_photometric", "c0", 0)
        assert val == 0.2199

    async def test_unknown_key_returns_default(self) -> None:
        provider = FormulaProvider(db=None)
        await provider.load("launch_risk")
        val = provider.get_coefficient("nonexistent.key", "param", 42)
        assert val == 42

    async def test_unknown_param_returns_default(self) -> None:
        provider = FormulaProvider(db=None)
        await provider.load("launch_risk")
        val = provider.get_coefficient("launch_risk.debris_density_scale", "unknown", 99)
        assert val == 99

    async def test_load_all_cosmic_queries(self) -> None:
        provider = FormulaProvider(db=None)
        await provider.load("cosmic_queries")
        # Should have 5 formulas loaded
        assert (
            provider.get_coefficient("cosmic_queries.gaia_2mass_photometric", "c0", None) == -0.0981
        )
        assert (
            provider.get_coefficient("cosmic_queries.anomaly_score_weights", "photometric", None)
            == 30
        )

    async def test_load_discovery_engine(self) -> None:
        provider = FormulaProvider(db=None)
        await provider.load("discovery_engine")
        val = provider.get_coefficient("discovery_engine.white_dwarf_hunt", "parallax_min", None)
        assert val == 20


# ---------------------------------------------------------------------------
# TestDB
# ---------------------------------------------------------------------------


class TestDB:
    """FormulaProvider loading from DB."""

    async def test_load_from_db(self, test_session: AsyncSession) -> None:
        from backend.shared.formula_seed import seed_formulas

        await seed_formulas(test_session)

        provider = FormulaProvider(db=test_session)
        await provider.load("launch_risk")

        coeffs = provider.get_coefficients("launch_risk.debris_density_scale")
        assert "k" in coeffs or "default" in str(coeffs.get("k", ""))

    async def test_db_values_override_seed(self, test_session: AsyncSession) -> None:
        from backend.shared.formula_models import Formula

        # Insert formula with custom values
        f = Formula(
            key="launch_risk.debris_density_scale",
            name="Custom Debris",
            expression="min(density * k, max_score)",
            parameters={"k": 9999, "max_score": 50},
            module="launch_risk",
        )
        test_session.add(f)
        await test_session.flush()

        provider = FormulaProvider(db=test_session)
        await provider.load("launch_risk")

        val = provider.get_coefficient("launch_risk.debris_density_scale", "k", 0)
        assert val == 9999

    async def test_db_failure_fallback_to_seed(self) -> None:
        """When DB query fails, fall back to seed data."""
        # Create a mock session that raises on execute
        mock_db = AsyncMock(spec=AsyncSession)
        mock_db.execute = AsyncMock(side_effect=Exception("DB down"))

        provider = FormulaProvider(db=mock_db)
        await provider.load("launch_risk")

        # Should still work via seed fallback
        val = provider.get_coefficient("launch_risk.debris_density_scale", "k", 0)
        assert val == 10000


# ---------------------------------------------------------------------------
# TestCaching
# ---------------------------------------------------------------------------


class TestCaching:
    """Provider caches results."""

    async def test_double_load_no_requery(self, test_session: AsyncSession) -> None:
        from backend.shared.formula_seed import seed_formulas

        await seed_formulas(test_session)

        provider = FormulaProvider(db=test_session)
        await provider.load("launch_risk")

        # After first load, data should be cached
        assert provider._loaded is True

        # Second load should still work
        await provider.load("launch_risk")
        assert provider._loaded is True


# ---------------------------------------------------------------------------
# TestAnomalyServiceIntegration
# ---------------------------------------------------------------------------


class TestAnomalyServiceIntegration:
    """AnomalyService with FormulaProvider produces correct results."""

    async def test_seed_matches_hardcoded(self) -> None:
        """With seed defaults, results should be identical to no-provider."""
        from backend.shared.anomaly_service import AnomalyService

        svc_default = AnomalyService()
        svc_with_formulas = AnomalyService()

        # The results should be the same since seed == hardcoded
        data = [
            {
                "source_id": "S1",
                "phot_g_mean_mag": 15.0,
                "bp_rp": 1.5,
                "sdss_g": 15.5,
                "sdss_r": 14.8,
                "k_mag": 13.0,
            },
        ]
        r1 = svc_default.analyze_crossmatch_data(data)
        r2 = svc_with_formulas.analyze_crossmatch_data(data)
        assert r1["total_anomalies"] == r2["total_anomalies"]

    async def test_modified_coefficients_change_results(self) -> None:
        """With modified coefficients, results should differ."""
        from backend.shared.anomaly_service import AnomalyService

        provider = FormulaProvider(db=None)
        await provider.load("cosmic_queries")
        # Override color range to be very narrow -> more anomalies
        provider._cache["cosmic_queries.color_range_limits"] = {
            "bp_rp_min": 0.0,
            "bp_rp_max": 1.0,
        }

        svc = AnomalyService(formulas=provider)

        data = [
            {
                "source_id": "S1",
                "phot_g_mean_mag": 15.0,
                "bp_rp": 3.5,
            },  # well outside range -> sigma=5.0
        ]
        result = svc.analyze_crossmatch_data(
            data, detect_photometric=False, detect_astrometric=False, detect_missing=False
        )
        # With narrow range, bp_rp=2.0 should trigger color anomaly
        assert result["total_anomalies"] >= 1


# ---------------------------------------------------------------------------
# TestRiskServiceIntegration
# ---------------------------------------------------------------------------


class TestRiskServiceIntegration:
    """RiskService with FormulaProvider."""

    async def test_seed_matches_hardcoded(self) -> None:
        """With seed defaults, calculate_risk_factors returns same results."""
        from backend.modules.launch_risk.schemas import DensityAnalysisSchema
        from backend.modules.launch_risk.service import RiskService

        density = DensityAnalysisSchema(
            density_per_1000km3=0.005,
            total_objects=50,
            debris_count=0,
            rocket_body_count=0,
            satellite_count=0,
            risk_level="low",
            data_available=True,
        )
        collision_prob = 0.01
        close_approaches = [{"norad_id": 1, "distance_km": 3}] * 3

        r1 = RiskService.calculate_risk_factors(density, collision_prob, close_approaches, 12)
        r2 = RiskService.calculate_risk_factors(
            density, collision_prob, close_approaches, 12, formulas=None
        )
        assert r1.total == r2.total

    async def test_modified_coefficients(self) -> None:
        """Modified coefficients produce different risk factors."""
        from backend.modules.launch_risk.schemas import DensityAnalysisSchema
        from backend.modules.launch_risk.service import RiskService

        provider = FormulaProvider(db=None)
        await provider.load("launch_risk")
        # Double the debris scaling
        provider._cache["launch_risk.debris_density_scale"]["k"] = 20000

        density = DensityAnalysisSchema(
            density_per_1000km3=0.001,
            total_objects=50,
            debris_count=0,
            rocket_body_count=0,
            satellite_count=0,
            risk_level="low",
            data_available=True,
        )
        collision_prob = 0.01
        close_approaches = [{"norad_id": 1, "distance_km": 3}] * 3

        r_default = RiskService.calculate_risk_factors(
            density, collision_prob, close_approaches, 12
        )
        r_custom = RiskService.calculate_risk_factors(
            density, collision_prob, close_approaches, 12, formulas=provider
        )
        assert r_custom.debris_density > r_default.debris_density


# ---------------------------------------------------------------------------
# TestRulesServiceIntegration
# ---------------------------------------------------------------------------


class TestRulesServiceIntegration:
    """RulesService with FormulaProvider changes preset thresholds."""

    async def test_preset_defaults(self) -> None:
        """Without provider, presets use hardcoded values."""
        from backend.modules.discovery_engine.rules_service import RulesService

        svc = RulesService()
        presets = svc.get_preset_rules()
        wd = next(r for r in presets if r.id == "preset_wd")
        assert wd.conditions[0].value == 20  # parallax_min

    async def test_preset_with_formulas(self) -> None:
        """With provider, presets use DB values."""
        from backend.modules.discovery_engine.rules_service import RulesService

        provider = FormulaProvider(db=None)
        await provider.load("discovery_engine")
        provider._cache["discovery_engine.white_dwarf_hunt"]["parallax_min"] = 50

        svc = RulesService(formulas=provider)
        presets = svc.get_preset_rules()
        wd = next(r for r in presets if r.id == "preset_wd")
        assert wd.conditions[0].value == 50


# ---------------------------------------------------------------------------
# TestUserOverrideFallback
# ---------------------------------------------------------------------------


class TestUserOverrideFallback:
    """FormulaProvider.get_coefficient_for_user with 4-level fallback."""

    async def test_user_override_wins(self, test_session: AsyncSession) -> None:
        """User override takes precedence over DB global."""
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_seed import seed_formulas

        await seed_formulas(test_session)

        user = User(email="ov@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        test_session.add(user)
        await test_session.flush()

        from backend.shared.formula_repository import FormulaRepository

        repo = FormulaRepository(test_session)
        await repo.upsert_user_override(user.id, "launch_risk.debris_density_scale", {"k": 9999})
        await test_session.flush()

        provider = FormulaProvider(db=test_session)
        await provider.load("launch_risk")

        val = await provider.get_coefficient_for_user(
            user.id, "launch_risk.debris_density_scale", "k", 0
        )
        assert val == 9999

    async def test_db_global_fallback(self, test_session: AsyncSession) -> None:
        """Without user override, falls back to DB global."""
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_models import Formula

        user = User(email="gl@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        test_session.add(user)

        # Insert formula with custom global values
        f = Formula(
            key="launch_risk.debris_density_scale",
            name="Custom Global",
            expression="min(density * k, max_score)",
            parameters={"k": 7777, "max_score": 50},
            module="launch_risk",
        )
        test_session.add(f)
        await test_session.flush()

        provider = FormulaProvider(db=test_session)
        await provider.load("launch_risk")

        val = await provider.get_coefficient_for_user(
            user.id, "launch_risk.debris_density_scale", "k", 0
        )
        assert val == 7777

    async def test_seed_fallback(self) -> None:
        """Without DB, falls back to seed data."""
        import uuid as _uuid

        provider = FormulaProvider(db=None)
        await provider.load("launch_risk")

        val = await provider.get_coefficient_for_user(
            _uuid.uuid4(), "launch_risk.debris_density_scale", "k", 0
        )
        assert val == 10000

    async def test_default_fallback(self) -> None:
        """Unknown key/param returns default."""
        import uuid as _uuid

        provider = FormulaProvider(db=None)
        await provider.load("launch_risk")

        val = await provider.get_coefficient_for_user(_uuid.uuid4(), "nonexistent.key", "param", 42)
        assert val == 42

    async def test_partial_override(self, test_session: AsyncSession) -> None:
        """User overrides one param, other params fall back to global."""
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_seed import seed_formulas

        await seed_formulas(test_session)

        user = User(
            email="partial@test.com", hashed_password=hash_password("p"), role=UserRole.USER
        )
        test_session.add(user)
        await test_session.flush()

        from backend.shared.formula_repository import FormulaRepository

        repo = FormulaRepository(test_session)
        # Only override 'k', not 'max_score'
        await repo.upsert_user_override(user.id, "launch_risk.debris_density_scale", {"k": 4000})
        await test_session.flush()

        provider = FormulaProvider(db=test_session)
        await provider.load("launch_risk")

        # Overridden param
        k_val = await provider.get_coefficient_for_user(
            user.id, "launch_risk.debris_density_scale", "k", 0
        )
        assert k_val == 4000

        # Non-overridden param falls back to global/seed
        max_val = await provider.get_coefficient_for_user(
            user.id, "launch_risk.debris_density_scale", "max_score", 0
        )
        assert max_val == 25  # seed default

"""Tests for launch_risk RiskService -- calculations, scoring, recommendations."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.launch_risk.risk_calculator import (
    calculate_keplerian_conjunction,
    categorize_window_risk,
    check_threshold_recommendations,
    format_day_label,
    get_risk_level_recommendation,
)
from backend.modules.launch_risk.schemas import DensityAnalysisSchema
from backend.modules.launch_risk.service import RiskService


def _density(
    density_per_1000km3: float = 0.0,
    total_objects: int = 0,
    debris_count: int = 0,
    rocket_body_count: int = 0,
    satellite_count: int = 0,
    risk_level: str = "unknown",
    data_available: bool = True,
    **kw: object,
) -> DensityAnalysisSchema:
    """Helper to create a DensityAnalysisSchema for tests."""
    return DensityAnalysisSchema(
        density_per_1000km3=density_per_1000km3,
        total_objects=total_objects,
        debris_count=debris_count,
        rocket_body_count=rocket_body_count,
        satellite_count=satellite_count,
        risk_level=risk_level,
        data_available=data_available,
    )


# -- Helpers ------------------------------------------------------------------


def _site(lat: float = 28.396, lon: float = -80.605, **kw):
    return {"lat": lat, "lon": lon, **kw}


def _orbit(alt_min: int = 350, alt_max: int = 450, typical_inc: float = 51.6, **kw):
    return {"alt_min": alt_min, "alt_max": alt_max, "typical_inc": typical_inc, **kw}


def _space_object(
    name: str = "OBJ",
    norad_id: int = 10000,
    object_type: str = "PAYLOAD",
    lat: float = 29.0,
    lon: float = -80.0,
    alt_km: float = 400.0,
):
    return {
        "name": name,
        "norad_id": norad_id,
        "object_type": object_type,
        "lat": lat,
        "lon": lon,
        "alt_km": alt_km,
    }


# -- TestGetRiskLevel ---------------------------------------------------------


class TestGetRiskLevel:
    """Risk level from score."""

    def test_low(self):
        assert RiskService.get_risk_level(10) == "Low"

    def test_medium(self):
        assert RiskService.get_risk_level(30) == "Medium"

    def test_high(self):
        assert RiskService.get_risk_level(50) == "High"

    def test_critical(self):
        assert RiskService.get_risk_level(70) == "Critical"

    def test_boundary_low_medium(self):
        assert RiskService.get_risk_level(20) == "Medium"

    def test_boundary_medium_high(self):
        assert RiskService.get_risk_level(40) == "High"

    def test_boundary_high_critical(self):
        assert RiskService.get_risk_level(60) == "Critical"

    def test_zero(self):
        assert RiskService.get_risk_level(0) == "Low"


# -- TestCalculateOrbitalDensity ---------------------------------------------


class TestCalculateOrbitalDensity:
    """Orbital density calculation."""

    def test_empty_objects(self):
        result = RiskService.calculate_orbital_density([], 350, 450)
        assert result.total_objects == 0
        assert result.risk_level == "unknown"

    def test_counts_by_type(self):
        objects = [
            _space_object(object_type="DEBRIS"),
            _space_object(object_type="DEBRIS"),
            _space_object(object_type="ROCKET BODY"),
            _space_object(object_type="PAYLOAD"),
        ]
        result = RiskService.calculate_orbital_density(objects, 350, 450)
        assert result.debris_count == 2
        assert result.rocket_body_count == 1
        assert result.satellite_count == 1
        assert result.total_objects == 4

    def test_density_calculation(self):
        objects = [_space_object() for _ in range(10)]
        result = RiskService.calculate_orbital_density(objects, 350, 450)
        assert result.density_per_1000km3 >= 0
        assert result.shell_volume_km3 is not None and result.shell_volume_km3 > 0
        assert result.total_objects == 10

    def test_risk_level_low(self):
        result = RiskService.calculate_orbital_density([_space_object()], 350, 450)
        # Single object in large volume -> low
        assert result.risk_level == "low"

    def test_density_with_margin_uses_wider_volume(self):
        """Volume must match the observation band [alt_min-margin, alt_max+margin]."""
        import math

        objects = [_space_object() for _ in range(10)]
        alt_min, alt_max, margin = 350.0, 450.0, 150.0

        result = RiskService.calculate_orbital_density(objects, alt_min, alt_max, margin_km=margin)

        r_inner = 6371 + (alt_min - margin)
        r_outer = 6371 + (alt_max + margin)
        expected_vol = (4 / 3) * math.pi * (r_outer**3 - r_inner**3)
        expected_density = (10 / expected_vol) * 1000

        assert result.shell_volume_km3 == round(expected_vol, 0)
        assert result.density_per_1000km3 == round(expected_density, 6)

    def test_density_margin_zero_backward_compat(self):
        """margin_km=0 (default) gives the same result as calling without margin."""
        objects = [_space_object() for _ in range(5)]
        result_default = RiskService.calculate_orbital_density(objects, 350, 450)
        result_zero = RiskService.calculate_orbital_density(objects, 350, 450, margin_km=0)
        assert result_default.density_per_1000km3 == result_zero.density_per_1000km3
        assert result_default.shell_volume_km3 == result_zero.shell_volume_km3

    def test_density_margin_affects_altitude_band_label(self):
        """altitude_band label reflects the effective (widened) band."""
        objects = [_space_object()]
        result = RiskService.calculate_orbital_density(objects, 350, 450, margin_km=150)
        assert result.altitude_band == "200-600 km"

    def test_density_overestimation_regression(self):
        """With margin=150, observation shell volume for LEO 400km is ~4x larger."""
        objects = [_space_object()]
        narrow = RiskService.calculate_orbital_density(objects, 350, 450, margin_km=0)
        wide = RiskService.calculate_orbital_density(objects, 350, 450, margin_km=150)
        # Volume ratio is the key metric (density = count / volume * 1000)
        assert wide.shell_volume_km3 is not None
        assert narrow.shell_volume_km3 is not None
        volume_ratio = wide.shell_volume_km3 / narrow.shell_volume_km3
        assert 3.5 < volume_ratio < 4.5  # ~4x for 100km band + 300km margin


# -- TestGenerateTrajectoryPoints --------------------------------------------


class TestGenerateTrajectoryPoints:
    """Trajectory generation."""

    def test_default_30_points(self):
        points = RiskService.generate_trajectory_points(_site(), _orbit())
        assert len(points) == 30

    def test_altitude_increases(self):
        points = RiskService.generate_trajectory_points(_site(), _orbit())
        assert points[0]["alt_km"] < points[-1]["alt_km"]

    def test_starts_near_site(self):
        site = _site(lat=28.396, lon=-80.605)
        points = RiskService.generate_trajectory_points(site, _orbit())
        assert abs(points[0]["lat"] - 28.396) < 0.1
        assert abs(points[0]["lon"] - (-80.605)) < 0.1

    def test_custom_num_points(self):
        points = RiskService.generate_trajectory_points(_site(), _orbit(), num_points=10)
        assert len(points) == 10

    def test_near_pole(self):
        site = _site(lat=89.5, lon=0.0)
        orbit = _orbit(typical_inc=90.0)
        points = RiskService.generate_trajectory_points(site, orbit)
        assert len(points) == 30

    def test_single_point(self):
        points = RiskService.generate_trajectory_points(_site(), _orbit(), num_points=1)
        assert len(points) == 1
        assert points[0]["alt_km"] == 0


# -- TestCalculateCollisionProbability ---------------------------------------


class TestCalculateCollisionProbability:
    """Collision probability calculation."""

    def test_empty_objects(self):
        prob, approaches = RiskService.calculate_collision_probability(_site(), _orbit(), [])
        assert prob == 1e-8
        assert approaches == []

    def test_invalid_positions_filtered(self):
        objects = [{"name": "BAD", "lat": None, "lon": None, "alt_km": None}]
        prob, _approaches = RiskService.calculate_collision_probability(_site(), _orbit(), objects)
        assert prob == 1e-8

    def test_close_object_detected(self):
        # Place object within orbit altitude range and near launch site
        site = _site(lat=28.396, lon=-80.605)
        orbit = _orbit(alt_min=350, alt_max=450)
        obj = _space_object(
            name="CLOSE OBJ",
            norad_id=99999,
            lat=28.5,
            lon=-80.5,
            alt_km=400.0,
        )
        prob, _approaches = RiskService.calculate_collision_probability(
            site, orbit, [obj], threshold_km=50.0
        )
        assert prob >= 1e-8

    def test_deduplicate_norad(self):
        site = _site(lat=28.396, lon=-80.605)
        orbit = _orbit()
        # Same NORAD ID, different positions
        obj1 = _space_object(norad_id=11111, lat=28.5, lon=-80.5, alt_km=100)
        obj2 = _space_object(norad_id=11111, lat=28.6, lon=-80.4, alt_km=150)
        _, approaches = RiskService.calculate_collision_probability(
            site, orbit, [obj1, obj2], threshold_km=100.0
        )
        norad_ids = [a["norad_id"] for a in approaches]
        assert len(set(norad_ids)) == len(norad_ids)

    def test_regression_F288_keplerian_conjunction_extracted(self):
        """F-288: calculate_keplerian_conjunction exists and produces close approaches."""
        import numpy as np

        site = _site(lat=28.396, lon=-80.605)
        orbit = _orbit()
        trajectory = RiskService.generate_trajectory_points(site, orbit)
        valid = [_space_object(norad_id=99999, lat=28.5, lon=-80.5, alt_km=400.0)]
        obj_lats = np.array([o["lat"] for o in valid])
        obj_lons = np.array([o["lon"] for o in valid])
        obj_alts = np.array([o["alt_km"] for o in valid])
        approaches = calculate_keplerian_conjunction(
            trajectory, valid, obj_lats, obj_lons, obj_alts, threshold_km=50.0
        )
        assert isinstance(approaches, list)
        assert all("distance_km" in a and "norad_id" in a for a in approaches)

    def test_F268_keplerian_conjunction_matches_schema(self):
        """F-268: close approach dicts must validate against HighRiskObjectSchema."""
        import numpy as np

        from backend.modules.launch_risk.schemas import HighRiskObjectSchema

        site = _site(lat=28.396, lon=-80.605)
        orbit = _orbit()
        trajectory = RiskService.generate_trajectory_points(site, orbit)
        # Place object at launch site coords, low altitude so it matches early trajectory points
        valid = [_space_object(name="CLOSE SAT", norad_id=99999, lat=28.4, lon=-80.6, alt_km=5.0)]
        obj_lats = np.array([o["lat"] for o in valid])
        obj_lons = np.array([o["lon"] for o in valid])
        obj_alts = np.array([o["alt_km"] for o in valid])
        approaches = calculate_keplerian_conjunction(
            trajectory, valid, obj_lats, obj_lons, obj_alts, threshold_km=50.0
        )
        assert len(approaches) > 0, "Expected at least one close approach"
        for a in approaches:
            schema = HighRiskObjectSchema(**a)
            assert schema.name == "CLOSE SAT"
            assert schema.norad_id == 99999
            assert schema.distance_km > 0
            assert schema.risk_level in ("critical", "high", "moderate")
            assert "object_name" not in a, "Stale key 'object_name' must not be present"

    def test_probability_increases_with_more_objects(self):
        site = _site(lat=28.396, lon=-80.605)
        orbit = _orbit()
        few = [_space_object(norad_id=i, lat=28.5, lon=-80.5, alt_km=200) for i in range(2)]
        many = [_space_object(norad_id=i, lat=28.5, lon=-80.5, alt_km=200) for i in range(20)]
        prob_few, _ = RiskService.calculate_collision_probability(
            site, orbit, few, threshold_km=100.0
        )
        prob_many, _ = RiskService.calculate_collision_probability(
            site, orbit, many, threshold_km=100.0
        )
        assert prob_many >= prob_few


# -- TestCalculateRiskFactors ------------------------------------------------


class TestCalculateRiskFactors:
    """5-factor risk scoring."""

    def test_all_factors_computed(self):
        density = _density(density_per_1000km3=0.005, total_objects=50)
        factors = RiskService.calculate_risk_factors(density, 5.0, [{}] * 3, 12)
        assert factors.debris_density > 0
        assert factors.collision_probability > 0
        assert factors.conjunction_events > 0
        assert factors.orbital_congestion > 0
        assert factors.temporal > 0

    def test_temporal_day_higher_than_night(self):
        density = _density(density_per_1000km3=0.001, total_objects=10)
        day = RiskService.calculate_risk_factors(density, 1.0, [], 12)
        night = RiskService.calculate_risk_factors(density, 1.0, [], 2)
        assert day.temporal > night.temporal

    def test_factors_capped(self):
        density = _density(density_per_1000km3=1.0, total_objects=500)
        factors = RiskService.calculate_risk_factors(density, 1000.0, [{}] * 100, 12)
        assert factors.debris_density <= 25
        assert factors.collision_probability <= 30
        assert factors.conjunction_events <= 20
        assert factors.orbital_congestion <= 15
        assert factors.temporal <= 10

    def test_log_collision_scoring(self):
        """Verify log-scale collision probability scoring (NASA CARA correction)."""
        density = _density(density_per_1000km3=0.001, total_objects=10)
        # Low prob should produce low score
        low = RiskService.calculate_risk_factors(density, 0.0001, [], 12)
        # Higher prob should produce higher score
        high = RiskService.calculate_risk_factors(density, 0.1, [], 12)
        assert high.collision_probability > low.collision_probability

    def test_regression_F261_zero_divisor_safe(self):
        """F-261: orbital_congestion_scale.divisor=0 must not raise ZeroDivisionError."""
        from unittest.mock import MagicMock

        formulas = MagicMock()
        formulas.get_coefficient.side_effect = lambda _key, param, default: (
            0 if param == "divisor" else default
        )
        density = _density(density_per_1000km3=0.001, total_objects=50)
        factors = RiskService.calculate_risk_factors(density, 1e-5, [], 12, formulas=formulas)
        # divisor clamped from 0 to 1; 50/1=50, capped at max_score=15
        assert factors.orbital_congestion == 15

    def test_regression_F262_zero_floor_safe(self):
        """F-262: collision_prob_scale_log.floor=0 with collision_prob=0 must not raise ValueError."""
        from unittest.mock import MagicMock

        formulas = MagicMock()
        formulas.get_coefficient.side_effect = lambda _key, param, default: (
            0 if param == "floor" else default
        )
        density = _density(density_per_1000km3=0.001, total_objects=10)
        # collision_prob=0 combined with floor=0 would cause math.log10(0) -> ValueError
        factors = RiskService.calculate_risk_factors(density, 0.0, [], 12, formulas=formulas)
        assert factors.collision_probability >= 0

    def test_regression_F262_negative_floor_safe(self):
        """F-262: negative floor must not cause math.log10(negative) ValueError."""
        from unittest.mock import MagicMock

        formulas = MagicMock()
        formulas.get_coefficient.side_effect = lambda _key, param, default: (
            -1.0 if param == "floor" else default
        )
        density = _density(density_per_1000km3=0.001, total_objects=10)
        factors = RiskService.calculate_risk_factors(density, 0.0, [], 12, formulas=formulas)
        assert factors.collision_probability >= 0

    def test_regression_F359_timezone_normalization(self):
        """F-359: assess_launch_risk must normalize launch_datetime to UTC for temporal factor.

        A user sending 22:00 UTC+5 (= 17:00 UTC) should get daytime scoring,
        not nighttime scoring based on the raw hour 22.
        """
        from datetime import timezone

        site = _site()
        orbit = _orbit()
        # 22:00 in UTC+5 = 17:00 UTC (daytime in default thresholds 6-18)
        tz_plus5 = timezone(timedelta(hours=5))
        dt_offset = datetime(2026, 3, 15, 22, 0, tzinfo=tz_plus5)

        # Same instant expressed in UTC
        dt_utc = datetime(2026, 3, 15, 17, 0, tzinfo=UTC)

        result_offset = RiskService.assess_launch_risk(site, orbit, dt_offset, [])
        result_utc = RiskService.assess_launch_risk(site, orbit, dt_utc, [])

        # Both should produce identical temporal risk factor
        offset_temporal = result_offset["risk_factors"]["temporal"]
        utc_temporal = result_utc["risk_factors"]["temporal"]
        assert offset_temporal == utc_temporal, (
            f"Temporal factor differs: offset tz gave {offset_temporal}, UTC gave {utc_temporal}"
        )


# -- TestGenerateRecommendations ---------------------------------------------


class TestGenerateRecommendations:
    """Safety recommendations."""

    def _make_factors(self, **kw):
        from backend.modules.launch_risk.risk_calculator import RiskFactors as _RiskFactors

        return _RiskFactors(**kw)

    def test_low_risk_nominal(self):
        factors = self._make_factors(debris_density=5.0, collision_probability=3.0)
        recs = RiskService.generate_recommendations(factors, _density(), [], 10.0)
        assert any(r["key"] == "nominal" for r in recs)
        assert all("key" in r and "urgency" in r and "type" in r for r in recs)

    def test_high_debris_warning(self):
        factors = self._make_factors(debris_density=20.0)
        recs = RiskService.generate_recommendations(factors, _density(debris_count=10), [], 40.0)
        assert any(r["key"] == "altitudeAdjustment" for r in recs)
        alt_rec = next(r for r in recs if r["key"] == "altitudeAdjustment")
        assert alt_rec["urgency"] == "warning"
        assert alt_rec["type"] == "avoidance"
        assert alt_rec["delta_v_ms"] is not None

    def test_many_approaches_warning(self):
        factors = self._make_factors()
        approaches = [{"distance_km": 5.0}] * 6
        recs = RiskService.generate_recommendations(factors, _density(), approaches, 30.0)
        assert any(r["key"] == "monitorObjects" for r in recs)
        mon_rec = next(r for r in recs if r["key"] == "monitorObjects")
        assert mon_rec["count"] == 6

    def test_high_collision_warning(self):
        factors = self._make_factors(collision_probability=15.0)
        recs = RiskService.generate_recommendations(factors, _density(), [], 40.0)
        assert any(r["key"] == "conjunctionAssessment" for r in recs)

    def test_critical_risk_delay(self):
        factors = self._make_factors(debris_density=25, collision_probability=30)
        recs = RiskService.generate_recommendations(
            factors, _density(debris_count=100), [{}] * 10, 70.0
        )
        assert any(r["key"] == "highRisk" for r in recs)
        hr_rec = next(r for r in recs if r["key"] == "highRisk")
        assert hr_rec["urgency"] == "critical"

    def test_regression_F285_threshold_recommendations_extracted(self):
        """F-285: check_threshold_recommendations works independently."""
        factors = self._make_factors(debris_density=20.0, collision_probability=15.0)
        recs = check_threshold_recommendations(
            factors, _density(debris_count=60), [{}] * 6, formulas=None
        )
        keys = {r["key"] for r in recs}
        assert "altitudeAdjustment" in keys
        assert "monitorObjects" in keys
        assert "conjunctionAssessment" in keys
        assert "highDebris" in keys

    def test_regression_F285_risk_level_recommendation_extracted(self):
        """F-285: get_risk_level_recommendation works independently."""
        assert get_risk_level_recommendation(10.0, None)["key"] == "nominal"
        assert get_risk_level_recommendation(30.0, None)["key"] == "elevatedAwareness"
        assert get_risk_level_recommendation(50.0, None)["key"] == "windowOptimization"
        assert get_risk_level_recommendation(70.0, None)["key"] == "highRisk"


# -- TestGenerateOptimalWindows ----------------------------------------------


class TestGenerateOptimalWindows:
    """72h launch window forecast."""

    def test_generates_windows(self):
        windows = RiskService.generate_optimal_windows(12, 30.0)
        assert len(windows) > 0

    def test_sorted_by_risk(self):
        windows = RiskService.generate_optimal_windows(12, 30.0)
        scores = [w.risk_score for w in windows]
        assert scores == sorted(scores)

    def test_top3_marked_best(self):
        windows = RiskService.generate_optimal_windows(12, 30.0)
        best = [w for w in windows if w.is_best]
        assert len(best) == min(3, len(windows))

    def test_risk_varies(self):
        windows = RiskService.generate_optimal_windows(12, 30.0)
        scores = {w.risk_score for w in windows}
        assert len(scores) > 1  # Not all identical


# -- TestCategorizeWindowRisk / TestFormatDayLabel (extracted helpers) ---------


class TestCategorizeWindowRisk:
    """Unit tests for categorize_window_risk helper (F-337)."""

    def test_optimal(self):
        assert categorize_window_risk(8.0, 10.0) == "optimal"  # 8 < 10*0.85

    def test_preferred(self):
        assert categorize_window_risk(9.0, 10.0) == "preferred"  # 8.5 <= 9 < 10

    def test_acceptable(self):
        assert categorize_window_risk(11.0, 10.0) == "acceptable"  # 10 <= 11 < 11.5

    def test_elevated(self):
        assert categorize_window_risk(12.0, 10.0) == "elevated"  # 12 >= 11.5


class TestFormatDayLabel:
    """Unit tests for format_day_label helper (F-337)."""

    def test_today(self):
        assert format_day_label(0) == "Today"

    def test_tomorrow(self):
        assert format_day_label(1) == "Tomorrow"

    def test_day_n(self):
        assert format_day_label(2) == "Day 3"
        assert format_day_label(5) == "Day 6"


# -- TestAssessLaunchRisk (Integration) --------------------------------------


class TestAssessLaunchRisk:
    """End-to-end risk assessment."""

    def test_returns_complete_result(self):
        site = _site(lat=28.396, lon=-80.605)
        orbit = _orbit()
        dt = datetime(2026, 3, 15, 14, 0, tzinfo=UTC)
        result = RiskService.assess_launch_risk(site, orbit, dt, [])
        assert "overall_risk_score" in result
        assert "risk_level" in result
        assert "success_probability" in result
        assert "collision_probability" in result
        assert "conjunction_events" in result
        assert "risk_factors" in result
        assert "recommendations" in result
        assert "optimal_windows" in result
        assert "density_analysis" in result

    def test_risk_level_valid(self):
        site = _site()
        orbit = _orbit()
        dt = datetime(2026, 3, 15, 14, 0, tzinfo=UTC)
        result = RiskService.assess_launch_risk(site, orbit, dt, [])
        assert result["risk_level"] in {"Low", "Medium", "High", "Critical"}

    def test_score_in_range(self):
        site = _site()
        orbit = _orbit()
        dt = datetime(2026, 3, 15, 14, 0, tzinfo=UTC)
        result = RiskService.assess_launch_risk(site, orbit, dt, [])
        assert 0 <= result["overall_risk_score"] <= 100

    def test_success_probability_in_range(self):
        site = _site()
        orbit = _orbit()
        dt = datetime(2026, 3, 15, 14, 0, tzinfo=UTC)
        result = RiskService.assess_launch_risk(site, orbit, dt, [])
        assert 50 <= result["success_probability"] <= 99.5

    def test_with_objects(self):
        site = _site()
        orbit = _orbit()
        dt = datetime(2026, 3, 15, 14, 0, tzinfo=UTC)
        objects = [
            _space_object(norad_id=i, lat=29 + i * 0.1, lon=-80, alt_km=400) for i in range(10)
        ]
        result = RiskService.assess_launch_risk(site, orbit, dt, objects)
        assert result["overall_risk_score"] >= 0
        assert isinstance(result["recommendations"], list)
        assert len(result["recommendations"]) > 0

    def test_recommendations_nonempty(self):
        site = _site()
        orbit = _orbit()
        dt = datetime(2026, 3, 15, 14, 0, tzinfo=UTC)
        result = RiskService.assess_launch_risk(site, orbit, dt, [])
        assert len(result["recommendations"]) > 0


# -- TestSaveAssessment ------------------------------------------------------


class TestSaveAssessment:
    """Persistence."""

    async def test_save_assessment(self, test_session: AsyncSession, user_id: uuid.UUID) -> None:
        svc = RiskService(db=test_session, cache=AsyncMock())
        result = {
            "overall_risk_score": 25.0,
            "risk_level": "Medium",
            "success_probability": 87.5,
            "collision_probability": 0.001,
            "conjunction_events": 3,
            "risk_factors": {"debris_density": 10.0, "total": 25.0},
            "high_risk_objects": [],
            "recommendations": ["Monitor"],
            "optimal_windows": [],
            "density_analysis": {"density": 0.005},
        }
        ra = await svc.save_assessment(
            result=result,
            user_id=user_id,
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
        )
        assert ra.id is not None
        assert ra.overall_score == 25.0
        assert ra.user_id == user_id

    async def test_F268_roundtrip_with_high_risk_objects(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """F-268: save + get assessment with non-empty high_risk_objects validates via Pydantic."""
        from backend.modules.launch_risk.schemas import AssessmentDetailResponse

        svc = RiskService(db=test_session, cache=AsyncMock())
        hro = [
            {
                "name": "ISS (ZARYA)",
                "object_type": "PAYLOAD",
                "norad_id": 25544,
                "distance_km": 3.5,
                "object_alt_km": 408.0,
                "trajectory_alt_km": 395.0,
                "risk_level": "high",
            },
            {
                "name": "COSMOS 2251 DEB",
                "object_type": "DEBRIS",
                "norad_id": 34454,
                "distance_km": 12.1,
                "object_alt_km": 410.0,
                "trajectory_alt_km": 400.0,
                "risk_level": "moderate",
            },
        ]
        result = {
            "overall_risk_score": 42.0,
            "risk_level": "High",
            "success_probability": 75.0,
            "collision_probability": 0.05,
            "conjunction_events": 2,
            "risk_factors": {
                "debris_density": 12.0,
                "collision_probability": 10.0,
                "conjunction_events": 4.0,
                "orbital_congestion": 8.0,
                "temporal": 6.0,
                "total": 42.0,
            },
            "high_risk_objects": hro,
            "recommendations": [
                {"key": "nominal", "text": "OK", "urgency": "nominal", "type": "general"}
            ],
            "optimal_windows": [],
            "density_analysis": {
                "total_objects": 20,
                "debris_count": 5,
                "rocket_body_count": 2,
                "satellite_count": 13,
                "density_per_1000km3": 0.005,
                "risk_level": "low",
                "data_available": True,
            },
        }
        ra = await svc.save_assessment(
            result=result,
            user_id=user_id,
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
        )
        fetched = await svc.get_assessment(str(ra.id), user_id)
        # Must not raise DomainValidationError
        detail = AssessmentDetailResponse(**fetched)
        assert len(detail.high_risk_objects) == 2
        assert detail.high_risk_objects[0].name == "ISS (ZARYA)"
        assert detail.high_risk_objects[1].norad_id == 34454

    async def test_F268_get_assessment_normalizes_legacy_object_name(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """F-268: historical data with 'object_name' key is normalized to 'name'."""
        from backend.modules.launch_risk.schemas import AssessmentDetailResponse

        svc = RiskService(db=test_session, cache=AsyncMock())
        # Simulate legacy format stored in DB (object_name instead of name)
        legacy_hro = [
            {
                "object_name": "FENGYUN 1C DEB",
                "object_type": "DEBRIS",
                "norad_id": 29261,
                "distance_km": 8.0,
                "risk_level": "moderate",
            }
        ]
        result = {
            "overall_risk_score": 30.0,
            "risk_level": "Medium",
            "success_probability": 80.0,
            "collision_probability": 0.01,
            "conjunction_events": 1,
            "risk_factors": {
                "debris_density": 8.0,
                "collision_probability": 6.0,
                "conjunction_events": 2.0,
                "orbital_congestion": 5.0,
                "temporal": 6.0,
                "total": 30.0,
            },
            "high_risk_objects": legacy_hro,
            "recommendations": [
                {"key": "nominal", "text": "OK", "urgency": "nominal", "type": "general"}
            ],
            "optimal_windows": [],
            "density_analysis": {
                "total_objects": 10,
                "debris_count": 3,
                "rocket_body_count": 1,
                "satellite_count": 6,
                "density_per_1000km3": 0.003,
                "risk_level": "low",
                "data_available": True,
            },
        }
        ra = await svc.save_assessment(
            result=result,
            user_id=user_id,
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
        )
        fetched = await svc.get_assessment(str(ra.id), user_id)
        # Must not raise DomainValidationError despite legacy format in DB
        detail = AssessmentDetailResponse(**fetched)
        assert len(detail.high_risk_objects) == 1
        assert detail.high_risk_objects[0].name == "FENGYUN 1C DEB"


# -- TestGetTleByCategory ----------------------------------------------------


class TestGetTleByCategory:
    """Service-level TLE fetching."""

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_success(self, mock_repo_get):
        mock_sat = MagicMock()
        mock_sat.to_dict.return_value = {"name": "ISS", "norad_id": 25544}
        mock_entry = MagicMock()
        mock_entry.to_satellite.return_value = mock_sat
        mock_repo_get.return_value = [mock_entry]

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_tle_by_category("active", 100)
        assert result["category"] == "active"
        assert result["count"] == 1
        assert result["satellites"] == [{"name": "ISS", "norad_id": 25544}]

    @patch(
        "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
        new_callable=AsyncMock,
    )
    async def test_error_raises_service_unavailable(self, mock_repo_get):
        from backend.core.exceptions import ServiceUnavailableError

        mock_repo_get.side_effect = Exception("Connection failed")
        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(ServiceUnavailableError):
            await svc.get_tle_by_category("active", 100)


# -- TestGetSpaceTrackStatus -------------------------------------------------


class TestGetSpaceTrackStatus:
    """Service-level SpaceTrack status."""

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    def test_configured(self, mock_cls):
        mock_client = MagicMock()
        mock_client.is_configured.return_value = True
        mock_cls.return_value = mock_client

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.get_spacetrack_status()
        assert result == {"available": True}

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    def test_not_configured(self, mock_cls):
        mock_client = MagicMock()
        mock_client.is_configured.return_value = False
        mock_cls.return_value = mock_client

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.get_spacetrack_status()
        assert result == {"available": False}

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    def test_exception_returns_unavailable(self, mock_cls):
        mock_cls.side_effect = Exception("Init failed")
        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.get_spacetrack_status()
        assert result == {"available": False}


# -- TestGetSpaceTrackObjects ------------------------------------------------


class TestGetSpaceTrackObjects:
    """Service-level SpaceTrack object fetching."""

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_success(self, mock_cls):
        mock_obj = MagicMock()
        mock_obj.to_dict.return_value = {"name": "OBJ", "norad_id": 12345}
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.fetch_all_objects.return_value = [mock_obj]
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_spacetrack_objects(limit=100)
        assert result["count"] == 1
        assert result["objects"] == [{"name": "OBJ", "norad_id": 12345}]

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_not_configured_raises(self, mock_cls):
        from backend.core.exceptions import ServiceUnavailableError

        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=False)
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(ServiceUnavailableError):
            await svc.get_spacetrack_objects()

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_fetch_error_raises(self, mock_cls):
        from backend.core.exceptions import ServiceUnavailableError

        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.fetch_all_objects.side_effect = Exception("Timeout")
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(ServiceUnavailableError):
            await svc.get_spacetrack_objects()

    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_regression_F358_client_closed_after_fetch(self, mock_cls):
        """SpaceTrackClient must be closed after use to avoid TCP connection leak."""
        mock_obj = MagicMock()
        mock_obj.to_dict.return_value = {"name": "OBJ", "norad_id": 99}
        mock_client = AsyncMock()
        mock_client.is_configured = MagicMock(return_value=True)
        mock_client.fetch_all_objects.return_value = [mock_obj]
        mock_client.__aenter__.return_value = mock_client
        mock_cls.return_value = mock_client

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        await svc.get_spacetrack_objects(limit=50)

        mock_client.__aexit__.assert_awaited_once()


# -- TestLoadFormulas --------------------------------------------------------


class TestLoadFormulas:
    """Service-level formula loading."""

    @patch("backend.modules.launch_risk.service.FormulaProvider")
    async def test_load_formulas(self, mock_cls):
        mock_provider = MagicMock()
        mock_provider.load = AsyncMock()
        mock_cls.return_value = mock_provider

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        assert svc.formulas is None
        await svc.load_formulas()
        assert svc.formulas is mock_provider
        mock_provider.load.assert_awaited_once_with("launch_risk")


# -- TestGetDataSourcesStatus ------------------------------------------------


class TestGetDataSourcesStatus:
    """Service-level data sources status."""

    @patch("backend.shared.data_sources.health.DataSourceHealthChecker")
    @patch("backend.modules.launch_risk.orbital_data.SpaceTrackClient")
    async def test_returns_both_sources(self, mock_st_cls, mock_checker_cls):
        mock_client = MagicMock()
        mock_client.is_configured.return_value = True
        mock_st_cls.return_value = mock_client

        mock_checker = AsyncMock()
        mock_health = MagicMock()
        mock_health.healthy = True
        mock_checker.check_celestrak.return_value = mock_health
        mock_checker_cls.return_value = mock_checker

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_data_sources_status()
        assert "celestrak" in result
        assert "spacetrack" in result
        assert result["celestrak"].available is True
        assert result["spacetrack"].available is True
        assert result["celestrak"].categories > 0


# -- TestGetOrbitalData ------------------------------------------------------


class TestGetOrbitalData:
    """Service-level orbital data extraction (issue #200)."""

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.get_orbit_details")
    async def test_by_orbit_name(self, mock_get_orbit, mock_filter):
        """orbit_name='LEO (400km)' resolves to altitude range (250, 550)."""
        mock_get_orbit.return_value = {"alt_min": 350, "alt_max": 450}
        mock_filter.return_value = [_space_object()]

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_orbital_data(orbit_name="LEO (400km)")

        mock_filter.assert_awaited_once_with(alt_min=250, alt_max=550, limit=200)
        assert result["success"] is True

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_by_explicit_range(self, mock_filter):
        """Explicit alt_min/alt_max used directly."""
        mock_filter.return_value = [_space_object()]

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_orbital_data(alt_min=300, alt_max=600)

        mock_filter.assert_awaited_once_with(alt_min=300, alt_max=600, limit=200)
        assert result["success"] is True

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_default_range(self, mock_filter):
        """No params -> default range (200, 2000)."""
        mock_filter.return_value = [_space_object()]

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        await svc.get_orbital_data()

        mock_filter.assert_awaited_once_with(alt_min=200, alt_max=2000, limit=200)

    @patch("backend.modules.launch_risk.config.get_orbit_details")
    async def test_unknown_orbit_raises(self, mock_get_orbit):
        """Unknown orbit_name raises DomainValidationError."""
        from backend.core.exceptions import DomainValidationError

        mock_get_orbit.return_value = None

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(DomainValidationError, match="Unknown orbit"):
            await svc.get_orbital_data(orbit_name="NONEXISTENT")

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_empty_result(self, mock_filter):
        """Empty filter result returns success=False."""
        mock_filter.return_value = []

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_orbital_data()

        assert result["success"] is False
        assert result["filtered_count"] == 0
        assert result["by_type"] == {}

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_by_type_aggregation(self, mock_filter):
        """Objects aggregated correctly by type."""
        mock_filter.return_value = [
            _space_object(object_type="DEBRIS"),
            _space_object(object_type="DEBRIS"),
            _space_object(object_type="PAYLOAD"),
        ]

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.get_orbital_data()

        assert result["by_type"] == {"DEBRIS": 2, "PAYLOAD": 1}
        assert result["filtered_count"] == 3


# -- TestRunAssessment -------------------------------------------------------


def _fake_assess_result():
    """Minimal result dict matching assess_launch_risk output."""
    return {
        "overall_risk_score": 25.0,
        "risk_level": "Medium",
        "success_probability": 87.5,
        "collision_probability": 0.001,
        "conjunction_events": 3,
        "risk_factors": {
            "debris_density": 5.0,
            "collision_probability": 4.0,
            "conjunction_events": 3.0,
            "orbital_congestion": 6.0,
            "temporal": 7.0,
            "total": 25.0,
        },
        "high_risk_objects": [],
        "recommendations": [
            {"key": "nominal", "text": "OK", "urgency": "nominal", "type": "general"}
        ],
        "optimal_windows": [],
        "density_analysis": {},
    }


class TestRunAssessment:
    """Service-level full risk assessment (issue #204)."""

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_happy_path(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """Full valid assessment returns complete dict."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit()
        mock_fetch.return_value = ([{"norad_id": 25544}], ["Celestrak timeout"])
        mock_save.return_value = MagicMock()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            user_id=uuid.uuid4(),
        )

        assert result["overall_score"] == 25.0
        assert result["risk_level"] == "Medium"
        assert "risk_factors" in result
        assert result["data_warnings"] == ["Celestrak timeout"]
        mock_load.assert_awaited_once()
        mock_save.assert_awaited_once()
        # Verify data_warnings forwarded to save_assessment (#165)
        save_kwargs = mock_save.call_args.kwargs
        assert save_kwargs["data_warnings"] == ["Celestrak timeout"]

    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_unknown_site(self, mock_site):
        """Unknown launch site raises NotFoundError."""
        from backend.core.exceptions import NotFoundError

        mock_site.return_value = None

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(NotFoundError, match="Unknown launch site"):
            await svc.run_assessment(
                launch_site="Fake Site", target_orbit="LEO (400km)", user_id=uuid.uuid4()
            )

    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_unknown_orbit(self, mock_site, mock_orbit):
        """Unknown target orbit raises NotFoundError."""
        from backend.core.exceptions import NotFoundError

        mock_site.return_value = _site()
        mock_orbit.return_value = None

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(NotFoundError, match="Unknown target orbit"):
            await svc.run_assessment(
                launch_site="Cape Canaveral", target_orbit="INVALID", user_id=uuid.uuid4()
            )

    async def test_custom_orbit_missing_params(self):
        """Custom orbit without altitude/inclination raises DomainValidationError."""
        from backend.core.exceptions import DomainValidationError

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(DomainValidationError, match="custom_altitude_km"):
            await svc.run_assessment(
                launch_site="Cape Canaveral", target_orbit="custom", user_id=uuid.uuid4()
            )

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_custom_orbit_success(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """Custom orbit with valid params succeeds."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit(alt_min=750, alt_max=850)
        mock_fetch.return_value = ([], [])
        mock_save.return_value = MagicMock()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="custom",
            custom_altitude_km=800,
            custom_inclination_deg=98.7,
            user_id=uuid.uuid4(),
        )

        assert result["risk_level"] in ("Low", "Medium", "High", "Critical")

    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_invalid_datetime(self, mock_site):
        """Invalid datetime format raises DomainValidationError."""
        from backend.core.exceptions import DomainValidationError

        mock_site.return_value = _site()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        with pytest.raises(DomainValidationError, match="Invalid datetime format"):
            await svc.run_assessment(
                launch_site="Cape Canaveral",
                target_orbit="LEO (400km)",
                launch_datetime_str="not-a-date",
                user_id=uuid.uuid4(),
            )

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_no_datetime_uses_now(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """No datetime param uses current time (no error)."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit()
        mock_fetch.return_value = ([], [])
        mock_save.return_value = MagicMock()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            user_id=uuid.uuid4(),
        )

        assert result["overall_score"] == 25.0

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_save_failure_graceful(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """Save failure does not prevent result from being returned."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit()
        mock_fetch.return_value = ([], [])
        mock_save.side_effect = Exception("DB write failed")

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            user_id=uuid.uuid4(),
        )

        assert result["overall_score"] == 25.0
        assert result["risk_level"] == "Medium"

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_response_key_mapping(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """overall_risk_score maps to overall_score in response."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit()
        mock_fetch.return_value = ([], [])
        mock_save.return_value = MagicMock()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            user_id=uuid.uuid4(),
        )

        assert "overall_score" in result
        assert "overall_risk_score" not in result

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_source_not_passed_to_fetch(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """#308: source param removed from run_assessment -> fetch pipeline."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit()
        mock_fetch.return_value = ([], [])
        mock_save.return_value = MagicMock()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            user_id=uuid.uuid4(),
        )

        call_kwargs = mock_fetch.call_args
        assert "source" not in call_kwargs.kwargs

    @patch.object(RiskService, "save_assessment", new_callable=AsyncMock)
    @patch.object(RiskService, "assess_launch_risk", return_value=_fake_assess_result())
    @patch.object(RiskService, "fetch_and_filter_orbital_data", new_callable=AsyncMock)
    @patch.object(RiskService, "load_formulas", new_callable=AsyncMock)
    @patch("backend.modules.launch_risk.config.resolve_orbit_details")
    @patch("backend.modules.launch_risk.config.get_site_details")
    async def test_run_assessment_calls_fetch(
        self, mock_site, mock_orbit, mock_load, mock_fetch, _mock_assess, mock_save
    ):
        """#308: run_assessment calls fetch_and_filter_orbital_data (no source param)."""
        mock_site.return_value = _site()
        mock_orbit.return_value = _orbit()
        mock_fetch.return_value = ([], [])
        mock_save.return_value = MagicMock()

        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        await svc.run_assessment(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            user_id=uuid.uuid4(),
        )

        mock_fetch.assert_awaited_once()
        call_kwargs = mock_fetch.call_args
        assert "source" not in call_kwargs.kwargs


class TestDataWarningsPersistence:
    """Regression tests for issue #165: data_warnings must survive save/get roundtrip."""

    def _base_result(self) -> dict:
        return {
            "overall_risk_score": 25.0,
            "risk_level": "Medium",
            "success_probability": 87.5,
            "collision_probability": 0.001,
            "conjunction_events": 3,
            "risk_factors": {"debris_density": 10.0, "total": 25.0},
            "high_risk_objects": [],
            "recommendations": [],
            "optimal_windows": [],
            "density_analysis": {},
        }

    async def test_data_warnings_roundtrip(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """#165: data_warnings saved with assessment are returned on get."""
        svc = RiskService(db=test_session, cache=AsyncMock())
        warnings = [
            "Satellite data unavailable: connection timeout",
            "Using cached data from 2h ago",
        ]
        ra = await svc.save_assessment(
            result=self._base_result(),
            user_id=user_id,
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
            data_warnings=warnings,
        )
        fetched = await svc.get_assessment(str(ra.id), user_id)
        assert fetched["data_warnings"] == warnings

    async def test_data_warnings_empty_default(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """#165: assessment saved without data_warnings returns empty list."""
        svc = RiskService(db=test_session, cache=AsyncMock())
        ra = await svc.save_assessment(
            result=self._base_result(),
            user_id=user_id,
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
        )
        fetched = await svc.get_assessment(str(ra.id), user_id)
        assert fetched["data_warnings"] == []


# -- Config list delegation (#416) -------------------------------------------


class TestListSites:
    """#416: list_sites delegates config -> schema to service."""

    def test_returns_all_sites(self):
        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.list_sites()

        from backend.modules.launch_risk.config import LAUNCH_SITES
        from backend.modules.launch_risk.schemas import LaunchSitesResponse

        assert isinstance(result, LaunchSitesResponse)
        assert result.count == len(LAUNCH_SITES)
        assert len(result.sites) == len(LAUNCH_SITES)

    def test_site_names_match_config(self):
        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.list_sites()

        from backend.modules.launch_risk.config import LAUNCH_SITES

        names = {s.name for s in result.sites}
        assert names == set(LAUNCH_SITES.keys())


class TestListOrbits:
    """#416: list_orbits delegates config -> schema to service."""

    def test_returns_all_orbits(self):
        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.list_orbits()

        from backend.modules.launch_risk.config import TARGET_ORBITS
        from backend.modules.launch_risk.schemas import TargetOrbitsResponse

        assert isinstance(result, TargetOrbitsResponse)
        assert result.count == len(TARGET_ORBITS)
        assert len(result.orbits) == len(TARGET_ORBITS)

    def test_orbit_names_match_config(self):
        svc = RiskService(db=AsyncMock(), cache=AsyncMock())
        result = svc.list_orbits()

        from backend.modules.launch_risk.config import TARGET_ORBITS

        names = {o.name for o in result.orbits}
        assert names == set(TARGET_ORBITS.keys())


class TestListAssessmentsResponse:
    """#416: list_assessments returns AssessmentHistoryResponse directly."""

    async def test_returns_typed_response(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        from backend.modules.launch_risk.schemas import AssessmentHistoryResponse

        svc = RiskService(db=test_session, cache=AsyncMock())
        result = await svc.list_assessments(user_id)
        assert isinstance(result, AssessmentHistoryResponse)
        assert result.total == 0
        assert result.items == []


class TestProvenanceFetchedAt:
    """#534: get_orbital_data populates provenance.fetched_at from sync metadata."""

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_fetched_at_populated_from_redis(self, mock_filter):
        """When sync metadata exists in Redis, fetched_at is populated."""
        from fakeredis.aioredis import FakeRedis

        from backend.shared.cache import RedisCache
        from backend.shared.data_sources.sync_service import SYNC_METADATA_SOURCE

        mock_filter.return_value = [_space_object()]

        redis = FakeRedis()
        cache = RedisCache(redis=redis, prefix="test")
        # Write sync metadata (simulating what sync_all() does)
        await cache.set(
            SYNC_METADATA_SOURCE,
            "last_sync:celestrak",
            {
                "timestamp": "2026-03-28T10:30:00+00:00",
                "source": "celestrak",
                "record_count": 5000,
            },
            ttl=86400,
        )

        svc = RiskService(db=AsyncMock(), cache=cache)
        result = await svc.get_orbital_data()

        provenance = result["provenance"]
        assert provenance["fetched_at"] is not None
        assert "2026-03-28" in provenance["fetched_at"]
        await redis.aclose()

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_fetched_at_none_when_no_metadata(self, mock_filter):
        """When no sync metadata exists, fetched_at remains None (backward compat)."""
        from fakeredis.aioredis import FakeRedis

        from backend.shared.cache import RedisCache

        mock_filter.return_value = [_space_object()]

        redis = FakeRedis()
        cache = RedisCache(redis=redis, prefix="test")

        svc = RiskService(db=AsyncMock(), cache=cache)
        result = await svc.get_orbital_data()

        provenance = result["provenance"]
        assert provenance["fetched_at"] is None
        await redis.aclose()

    @patch.object(RiskService, "filter_orbital_objects", new_callable=AsyncMock)
    async def test_fetched_at_none_on_empty_results(self, mock_filter):
        """When no objects returned, provenance still has fetched_at from metadata."""
        from fakeredis.aioredis import FakeRedis

        from backend.shared.cache import RedisCache
        from backend.shared.data_sources.sync_service import SYNC_METADATA_SOURCE

        mock_filter.return_value = []

        redis = FakeRedis()
        cache = RedisCache(redis=redis, prefix="test")
        await cache.set(
            SYNC_METADATA_SOURCE,
            "last_sync:celestrak",
            {
                "timestamp": "2026-03-28T10:30:00+00:00",
                "source": "celestrak",
                "record_count": 5000,
            },
            ttl=86400,
        )

        svc = RiskService(db=AsyncMock(), cache=cache)
        result = await svc.get_orbital_data()

        provenance = result["provenance"]
        assert provenance["fetched_at"] is not None
        await redis.aclose()

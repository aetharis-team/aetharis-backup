"""Tests for launch_risk Pydantic request/response schemas."""

import pytest
from pydantic import ValidationError

from backend.modules.launch_risk.schemas import (
    CelestrakStatusSchema,
    DataSourcesStatusResponse,
    DensityAnalysisSchema,
    HighRiskObjectSchema,
    LaunchSiteSchema,
    LaunchSitesResponse,
    OrbitalDataResponse,
    RecommendationSchema,
    RiskAssessmentRequest,
    RiskAssessmentResponse,
    RiskFactorsSchema,
    SpaceTrackStatusSchema,
    TargetOrbitSchema,
    TargetOrbitsResponse,
)


class TestRiskAssessmentRequest:
    """Validation of request schema."""

    def test_valid_request(self):
        req = RiskAssessmentRequest(
            launch_site="Cape Canaveral",
            target_orbit="LEO (400km)",
        )
        assert req.launch_site == "Cape Canaveral"
        assert req.target_orbit == "LEO (400km)"
        assert req.launch_datetime is None

    def test_with_launch_datetime(self):
        req = RiskAssessmentRequest(
            launch_site="Kourou (CSG)",
            target_orbit="GEO",
            launch_datetime="2026-03-15T14:30:00Z",
        )
        assert req.launch_datetime == "2026-03-15T14:30:00Z"

    def test_launch_site_required(self):
        with pytest.raises(ValidationError):
            RiskAssessmentRequest(target_orbit="LEO (400km)")

    def test_target_orbit_required(self):
        with pytest.raises(ValidationError):
            RiskAssessmentRequest(launch_site="Cape Canaveral")

    def test_empty_launch_site_rejected(self):
        with pytest.raises(ValidationError):
            RiskAssessmentRequest(launch_site="", target_orbit="LEO (400km)")


class TestRiskFactorsSchema:
    """Risk factors with computed total."""

    def test_all_factors(self):
        rf = RiskFactorsSchema(
            debris_density=10.0,
            collision_probability=8.0,
            conjunction_events=6.0,
            orbital_congestion=3.5,
            temporal=6.0,
            total=33.5,
        )
        assert rf.total == 33.5

    def test_zero_factors(self):
        rf = RiskFactorsSchema(
            debris_density=0.0,
            collision_probability=0.0,
            conjunction_events=0.0,
            orbital_congestion=0.0,
            temporal=0.0,
            total=0.0,
        )
        assert rf.total == 0.0


class TestRiskAssessmentResponse:
    """Full assessment response validation."""

    def test_valid_response(self):
        resp = RiskAssessmentResponse(
            overall_score=35.0,
            risk_level="Medium",
            success_probability=82.5,
            collision_probability=0.005,
            conjunction_events=7,
            risk_factors=RiskFactorsSchema(
                debris_density=12.0,
                collision_probability=8.0,
                conjunction_events=6.0,
                orbital_congestion=3.0,
                temporal=6.0,
                total=35.0,
            ),
            high_risk_objects=[],
            recommendations=[
                RecommendationSchema(
                    key="monitorObjects",
                    text="Monitor conjunction events",
                    urgency="caution",
                    type="monitoring",
                    count=7,
                )
            ],
            optimal_windows=[],
            density_analysis=DensityAnalysisSchema(
                total_objects=120,
                debris_count=0,
                rocket_body_count=0,
                satellite_count=0,
                density_per_1000km3=0.04,
                risk_level="low",
                data_available=True,
            ),
        )
        assert resp.risk_level == "Medium"
        assert resp.overall_score == 35.0


class TestLaunchSiteSchema:
    """Launch site metadata."""

    def test_valid_site(self):
        site = LaunchSiteSchema(
            name="Cape Canaveral",
            lat=28.396,
            lon=-80.605,
            country="USA",
            operator="NASA/SpaceX/ULA",
            description="Historic US launch site",
        )
        assert site.name == "Cape Canaveral"
        assert site.lat == 28.396

    def test_sites_response(self):
        resp = LaunchSitesResponse(
            sites=[
                LaunchSiteSchema(
                    name="Kourou (CSG)",
                    lat=5.236,
                    lon=-52.775,
                    country="French Guiana",
                    operator="ESA/Arianespace",
                    description="Europe's Spaceport",
                ),
            ],
            count=1,
        )
        assert resp.count == 1
        assert len(resp.sites) == 1


class TestTargetOrbitSchema:
    """Target orbit metadata."""

    def test_valid_orbit(self):
        orbit = TargetOrbitSchema(
            name="LEO (400km)",
            alt_min=350,
            alt_max=450,
            typical_inc=51.6,
            description="Low Earth Orbit",
            use_cases=["ISS resupply"],
        )
        assert orbit.alt_min == 350
        assert orbit.alt_max == 450

    def test_orbits_response(self):
        resp = TargetOrbitsResponse(
            orbits=[
                TargetOrbitSchema(
                    name="GEO",
                    alt_min=35700,
                    alt_max=35900,
                    typical_inc=0.0,
                    description="Geostationary Orbit",
                    use_cases=["Broadcasting"],
                ),
            ],
            count=1,
        )
        assert resp.count == 1


class TestOrbitalDataResponse:
    """Orbital data combined response."""

    def test_valid_response(self):
        resp = OrbitalDataResponse(
            success=True,
            objects=[{"norad_id": 25544, "name": "ISS"}],
            filtered_count=1,
            by_type={"PAYLOAD": 1},
        )
        assert resp.success is True
        assert resp.filtered_count == 1


class TestDataSourcesStatusResponse:
    """Data sources status."""

    def test_valid_response(self):
        resp = DataSourcesStatusResponse(
            celestrak=CelestrakStatusSchema(available=True, categories=5),
            spacetrack=SpaceTrackStatusSchema(available=False),
        )
        assert resp.celestrak.available is True
        assert resp.spacetrack.available is False


class TestHighRiskObjectSchema:
    """Close approach object."""

    def test_valid_object(self):
        obj = HighRiskObjectSchema(
            norad_id=25544,
            name="ISS (ZARYA)",
            distance_km=5.2,
            risk_level="High",
            object_type="PAYLOAD",
        )
        assert obj.norad_id == 25544
        assert obj.distance_km == 5.2

    def test_optional_fields(self):
        obj = HighRiskObjectSchema(
            norad_id=12345,
            name="DEBRIS",
            distance_km=18.0,
            risk_level="Low",
        )
        assert obj.object_type is None


class TestNewResponseSchemas:
    """Tests for TLE and SpaceTrack response schemas (F-151..F-154)."""

    def test_tle_categories_response(self):
        from backend.modules.launch_risk.schemas import TLECategoriesResponse

        resp = TLECategoriesResponse(categories={"active": "Satellites actifs"})
        assert resp.categories["active"] == "Satellites actifs"

    def test_tle_data_response(self):
        from backend.modules.launch_risk.schemas import TLEDataResponse

        resp = TLEDataResponse(
            category="active",
            count=1,
            satellites=[{"name": "ISS", "norad_id": 25544}],
        )
        assert resp.category == "active"
        assert resp.count == 1
        assert len(resp.satellites) == 1

    def test_spacetrack_status_response(self):
        from backend.modules.launch_risk.schemas import SpaceTrackStatusResponse

        resp = SpaceTrackStatusResponse(available=False)
        assert resp.available is False

    def test_spacetrack_objects_response(self):
        from backend.modules.launch_risk.schemas import SpaceTrackObjectsResponse

        resp = SpaceTrackObjectsResponse(
            count=1,
            objects=[{"name": "OBJ", "norad_id": 12345}],
        )
        assert resp.count == 1
        assert len(resp.objects) == 1

    def test_target_orbit_schema_requires_equatorial_default(self):
        orbit = TargetOrbitSchema(
            name="LEO (400km)",
            alt_min=350,
            alt_max=450,
            typical_inc=51.6,
            description="Low Earth Orbit",
            use_cases=["ISS resupply"],
        )
        assert orbit.requires_equatorial is False

    def test_target_orbit_schema_requires_equatorial_geo(self):
        orbit = TargetOrbitSchema(
            name="GEO",
            alt_min=35700,
            alt_max=35900,
            typical_inc=0.0,
            description="Geostationary Orbit",
            use_cases=["Broadcasting"],
            requires_equatorial=True,
        )
        assert orbit.requires_equatorial is True


class TestRegressionResponseModels:
    """F-149..F-154: All dict-returning endpoints must have a response_model."""

    def _get_route(self, router, path_fragment):
        from fastapi.routing import APIRoute

        return next(
            (r for r in router.routes if isinstance(r, APIRoute) and path_fragment in r.path),
            None,
        )

    def test_regression_F149_sites_detail_has_response_model(self):
        from backend.modules.launch_risk.router import router

        route = self._get_route(router, "/sites/{name}")
        assert route is not None
        assert route.response_model is not None

    def test_regression_F150_orbits_detail_has_response_model(self):
        from backend.modules.launch_risk.router import router

        route = self._get_route(router, "/orbits/{name}")
        assert route is not None
        assert route.response_model is not None

    def test_regression_F151_tle_categories_has_response_model(self):
        from backend.modules.launch_risk.router import router

        route = self._get_route(router, "/tle/categories")
        assert route is not None
        assert route.response_model is not None

    def test_regression_F152_tle_category_has_response_model(self):
        from backend.modules.launch_risk.router import router

        route = self._get_route(router, "/tle/{category}")
        assert route is not None
        assert route.response_model is not None

    def test_regression_F153_spacetrack_status_has_response_model(self):
        from backend.modules.launch_risk.router import router

        route = self._get_route(router, "/spacetrack/status")
        assert route is not None
        assert route.response_model is not None

    def test_regression_F154_spacetrack_objects_has_response_model(self):
        from backend.modules.launch_risk.router import router

        route = self._get_route(router, "/spacetrack/objects")
        assert route is not None
        assert route.response_model is not None

    def test_regression_F268_assessments_list_has_response_model(self):
        from backend.modules.launch_risk.router import router
        from backend.modules.launch_risk.schemas import AssessmentHistoryResponse

        route = self._get_route(router, "/assessments")
        assert route is not None
        assert route.response_model is AssessmentHistoryResponse

    def test_regression_F269_assessment_detail_has_response_model(self):
        from backend.modules.launch_risk.router import router
        from backend.modules.launch_risk.schemas import AssessmentDetailResponse

        routes = [
            r
            for r in router.routes
            if hasattr(r, "path")
            and r.path == "/assessments/{assessment_id}"
            and "GET" in getattr(r, "methods", set())
        ]
        assert len(routes) == 1
        assert routes[0].response_model is AssessmentDetailResponse

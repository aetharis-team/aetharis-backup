"""Tests for cosmic_queries Pydantic schemas -- validation, defaults, ranges."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from backend.modules.cosmic_queries.schemas import (
    AnomalyRequest,
    AnomalyResponse,
    CatalogsResponse,
    CrossmatchParams,
    InterpretAnomalyRequest,
    InterpretAnomalyResponse,
    InterpretQueryRequest,
    InterpretQueryResponse,
    LLMStatusResponse,
    ObjectResolveResponse,
    QueryHistoryResponse,
    QueryParams,
    QueryResponse,
    SavedQueryCreate,
    SavedQueryResponse,
    SavedQueryUpdate,
)


class TestQueryParams:
    def test_valid_defaults(self):
        qp = QueryParams(ra=10.0, dec=20.0)
        assert qp.radius == 0.1
        assert qp.limit == 500
        assert qp.catalogs == ["gaia"]

    def test_ra_out_of_range(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=361.0, dec=0.0)

    def test_ra_negative(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=-1.0, dec=0.0)

    def test_dec_out_of_range(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=0.0, dec=91.0)

    def test_dec_negative_edge(self):
        qp = QueryParams(ra=0.0, dec=-90.0)
        assert qp.dec == -90.0

    def test_radius_too_small(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=0.0, dec=0.0, radius=0.0001)

    def test_radius_too_large(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=0.0, dec=0.0, radius=6.0)

    def test_limit_too_small(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=0.0, dec=0.0, limit=0)

    def test_limit_too_large(self):
        with pytest.raises(ValidationError):
            QueryParams(ra=0.0, dec=0.0, limit=10001)


class TestCrossmatchParams:
    def test_valid_defaults(self):
        cp = CrossmatchParams(ra=10.0, dec=20.0)
        assert cp.max_sep_arcsec == 2.0

    def test_max_sep_range(self):
        with pytest.raises(ValidationError):
            CrossmatchParams(ra=0.0, dec=0.0, max_sep_arcsec=0.1)
        with pytest.raises(ValidationError):
            CrossmatchParams(ra=0.0, dec=0.0, max_sep_arcsec=11.0)


class TestAnomalyRequest:
    def test_valid_defaults(self):
        req = AnomalyRequest(data=[{"ra": 10.0, "dec": 20.0}])
        assert req.sigma_threshold == 3.0
        assert req.detect_photometric is True
        assert req.detect_astrometric is True
        assert req.detect_color is True
        assert req.detect_missing is True

    def test_sigma_out_of_range(self):
        with pytest.raises(ValidationError):
            AnomalyRequest(data=[], sigma_threshold=0.01)
        with pytest.raises(ValidationError):
            AnomalyRequest(data=[], sigma_threshold=101.0)


class TestInterpretAnomalyRequest:
    def test_valid(self):
        req = InterpretAnomalyRequest(anomaly={"type": "photometric", "sigma": 5.0})
        assert req.anomaly["type"] == "photometric"


class TestSavedQueryCreate:
    def test_valid(self):
        sq = SavedQueryCreate(name="my query", query_params={"ra": 10.0})
        assert sq.name == "my query"

    def test_name_too_long(self):
        with pytest.raises(ValidationError):
            SavedQueryCreate(name="x" * 101, query_params={})


class TestSavedQueryUpdate:
    def test_partial_update(self):
        su = SavedQueryUpdate(description="new desc")
        assert su.name is None
        assert su.description == "new desc"


class TestInterpretQueryRequest:
    def test_valid(self):
        req = InterpretQueryRequest(query="bright stars near M31")
        assert req.query == "bright stars near M31"
        assert req.context is None

    def test_with_context(self):
        req = InterpretQueryRequest(query="stars", context={"ra": 10.0})
        assert req.context == {"ra": 10.0}

    def test_empty_query_rejected(self):
        with pytest.raises(ValidationError):
            InterpretQueryRequest(query="")

    def test_query_too_long(self):
        with pytest.raises(ValidationError):
            InterpretQueryRequest(query="x" * 501)

    def test_query_max_length(self):
        req = InterpretQueryRequest(query="x" * 500)
        assert len(req.query) == 500


class TestInterpretQueryResponse:
    def test_success(self):
        resp = InterpretQueryResponse(
            success=True,
            intent="search_object",
            object_name="M31",
            ra=10.68,
            dec=41.27,
            catalogs=["gaia"],
        )
        assert resp.success is True
        assert resp.object_name == "M31"

    def test_minimal(self):
        resp = InterpretQueryResponse(success=False, error="LLM unavailable")
        assert resp.intent is None
        assert resp.ra is None
        assert resp.catalogs is None

    def test_with_resolved_coords(self):
        resp = InterpretQueryResponse(
            success=True,
            intent="search_object",
            resolved_coords={"ra": 10.68, "dec": 41.27},
        )
        assert resp.resolved_coords is not None
        assert resp.resolved_coords["ra"] == 10.68


class TestResponseSchemas:
    def test_query_response(self):
        qr = QueryResponse(
            success=True,
            count=10,
            total_fetched=50,
            is_truncated=False,
            data=[{"ra": 1}],
            catalog="gaia",
        )
        assert qr.count == 10
        assert qr.total_fetched == 50
        assert qr.is_truncated is False
        assert qr.message is None

    def test_catalogs_response(self):
        cr = CatalogsResponse(
            catalogs={
                "gaia": {
                    "name": "Gaia DR3",
                    "description": "ESA Gaia",
                    "bands": ["G", "BP", "RP"],
                    "wavelength": "optical",
                    "coverage": "all-sky",
                }
            }
        )
        assert "gaia" in cr.catalogs

    def test_object_resolve_response(self):
        orr = ObjectResolveResponse(name="M31", ra=10.6847, dec=41.2687)
        assert orr.name == "M31"

    def test_anomaly_response(self):
        ar = AnomalyResponse(
            success=True,
            total_sources=100,
            sources_with_anomalies=5,
            total_anomalies=8,
            anomaly_rate=5.0,
            by_type={"photometric": 3},
            by_severity={"high": 1},
            top_anomalies=[],
            source_anomalies={},
        )
        assert ar.anomaly_rate == 5.0

    def test_interpret_anomaly_response(self):
        iar = InterpretAnomalyResponse(success=True, interpretation="Possible variable star")
        assert iar.success is True

    def test_llm_status_response(self):
        lsr = LLMStatusResponse(available=True, provider="local", model="qwen2.5")
        assert lsr.error is None

    def test_query_history_response(self):
        qhr = QueryHistoryResponse(
            id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={"ra": 10.0},
            result_count=42,
            display_label="Gaia q",
            is_favorite=False,
            created_at=datetime.now(UTC),
        )
        assert qhr.result_count == 42

    def test_saved_query_response(self):
        sqr = SavedQueryResponse(
            id=uuid.uuid4(),
            name="bright stars",
            query_params={"ra": 0},
            created_at=datetime.now(UTC),
        )
        assert sqr.description is None

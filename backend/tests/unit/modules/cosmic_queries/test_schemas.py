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


class TestResponseSchemas:
    def test_query_response(self):
        qr = QueryResponse(
            success=True, count=10, data=[{"ra": 1}], catalog="gaia"
        )
        assert qr.count == 10
        assert qr.message is None

    def test_catalogs_response(self):
        cr = CatalogsResponse(catalogs={"gaia": {"name": "Gaia DR3"}})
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
        iar = InterpretAnomalyResponse(
            success=True, interpretation="Possible variable star"
        )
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

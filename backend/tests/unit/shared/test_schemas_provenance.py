"""Tests for DataProvenance, merge_provenance (backend.shared.schemas)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.shared.schemas import (
    SOURCE_ATTRIBUTIONS,
    DataProvenance,
    merge_provenance,
    resolve_attribution,
)

pytestmark = pytest.mark.unit


class TestDataProvenance:
    """DataProvenance model construction and serialization."""

    def test_basic_construction(self) -> None:
        prov = DataProvenance(
            source="celestrak",
            fetched_at=datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC),
            cache_age_seconds=120,
            is_stale=False,
        )
        assert prov.source == "celestrak"
        assert prov.cache_age_seconds == 120
        assert prov.is_stale is False

    def test_optional_fields_default_to_none(self) -> None:
        prov = DataProvenance(source="computed", is_stale=False)
        assert prov.fetched_at is None
        assert prov.cache_age_seconds is None

    def test_json_serialization(self) -> None:
        prov = DataProvenance(
            source="vizier:I/355/gaiadr3",
            fetched_at=datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC),
            cache_age_seconds=0,
            is_stale=False,
        )
        data = prov.model_dump(mode="json")
        assert data["source"] == "vizier:I/355/gaiadr3"
        assert isinstance(data["fetched_at"], str)
        assert data["cache_age_seconds"] == 0
        assert data["is_stale"] is False


class TestMergeProvenance:
    """merge_provenance() helper."""

    def test_single_provenance_returned_as_is(self) -> None:
        prov = DataProvenance(
            source="celestrak",
            fetched_at=datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC),
            cache_age_seconds=60,
            is_stale=False,
        )
        result = merge_provenance([prov])
        assert result is prov

    def test_merge_two_sources(self) -> None:
        p1 = DataProvenance(
            source="celestrak",
            fetched_at=datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC),
            cache_age_seconds=60,
            is_stale=False,
        )
        p2 = DataProvenance(
            source="spacetrack",
            fetched_at=datetime(2026, 3, 26, 11, 0, 0, tzinfo=UTC),
            cache_age_seconds=3660,
            is_stale=True,
        )
        result = merge_provenance([p1, p2])
        assert result.source == "celestrak+spacetrack"
        assert result.fetched_at == datetime(2026, 3, 26, 11, 0, 0, tzinfo=UTC)
        assert result.cache_age_seconds == 3660
        assert result.is_stale is True

    def test_merge_deduplicates_sources(self) -> None:
        p1 = DataProvenance(source="celestrak", is_stale=False)
        p2 = DataProvenance(source="celestrak", is_stale=False)
        result = merge_provenance([p1, p2])
        assert result.source == "celestrak"

    def test_merge_with_none_fetched_at(self) -> None:
        p1 = DataProvenance(
            source="celestrak",
            fetched_at=None,
            cache_age_seconds=None,
            is_stale=False,
        )
        p2 = DataProvenance(
            source="spacetrack",
            fetched_at=datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC),
            cache_age_seconds=100,
            is_stale=False,
        )
        result = merge_provenance([p1, p2])
        assert result.fetched_at == datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC)
        assert result.cache_age_seconds == 100

    def test_merge_all_none_timestamps(self) -> None:
        p1 = DataProvenance(source="a", is_stale=False)
        p2 = DataProvenance(source="b", is_stale=False)
        result = merge_provenance([p1, p2])
        assert result.fetched_at is None
        assert result.cache_age_seconds is None

    def test_merge_empty_raises(self) -> None:
        with pytest.raises(ValueError, match="Cannot merge empty"):
            merge_provenance([])

    def test_merge_is_stale_any_true(self) -> None:
        p1 = DataProvenance(source="a", is_stale=False)
        p2 = DataProvenance(source="b", is_stale=False)
        p3 = DataProvenance(source="c", is_stale=True)
        result = merge_provenance([p1, p2, p3])
        assert result.is_stale is True

    def test_merge_sorted_source_order(self) -> None:
        p1 = DataProvenance(source="z_source", is_stale=False)
        p2 = DataProvenance(source="a_source", is_stale=False)
        result = merge_provenance([p1, p2])
        assert result.source == "a_source+z_source"

    def test_merge_attributions_deduplicated_and_sorted(self) -> None:
        p1 = DataProvenance(
            source="celestrak",
            is_stale=False,
            attribution="T.S. Kelso, CelesTrak (celestrak.org)",
        )
        p2 = DataProvenance(
            source="spacetrack",
            is_stale=False,
            attribution="18th Space Defense Squadron, US Space Force, Space-Track.org",
        )
        p3 = DataProvenance(
            source="celestrak",
            is_stale=False,
            attribution="T.S. Kelso, CelesTrak (celestrak.org)",
        )
        result = merge_provenance([p1, p2, p3])
        # Deduplicated, sorted, joined with "; "
        assert result.attribution == (
            "18th Space Defense Squadron, US Space Force, Space-Track.org; "
            "T.S. Kelso, CelesTrak (celestrak.org)"
        )

    def test_merge_attributions_all_none(self) -> None:
        p1 = DataProvenance(source="internal_a", is_stale=False)
        p2 = DataProvenance(source="internal_b", is_stale=False)
        result = merge_provenance([p1, p2])
        assert result.attribution is None

    def test_merge_attributions_partial_none(self) -> None:
        p1 = DataProvenance(
            source="celestrak",
            is_stale=False,
            attribution="T.S. Kelso, CelesTrak (celestrak.org)",
        )
        p2 = DataProvenance(source="internal", is_stale=False)
        result = merge_provenance([p1, p2])
        assert result.attribution == "T.S. Kelso, CelesTrak (celestrak.org)"


class TestResolveAttribution:
    """resolve_attribution() helper."""

    def test_celestrak_source(self) -> None:
        assert resolve_attribution("celestrak") == SOURCE_ATTRIBUTIONS["celestrak"]

    def test_vizier_source_with_catalog_id(self) -> None:
        result = resolve_attribution("vizier:I/355/gaiadr3")
        assert result == SOURCE_ATTRIBUTIONS["vizier"]

    def test_spacetrack_source(self) -> None:
        assert resolve_attribution("spacetrack") == SOURCE_ATTRIBUTIONS["spacetrack"]

    def test_unknown_source_returns_none(self) -> None:
        assert resolve_attribution("internal_computed") is None

    def test_empty_source_returns_none(self) -> None:
        assert resolve_attribution("") is None


class TestDataProvenanceAttribution:
    """Attribution field on DataProvenance."""

    def test_attribution_defaults_to_none(self) -> None:
        prov = DataProvenance(source="computed", is_stale=False)
        assert prov.attribution is None

    def test_attribution_set_explicitly(self) -> None:
        prov = DataProvenance(
            source="celestrak",
            is_stale=False,
            attribution="T.S. Kelso, CelesTrak (celestrak.org)",
        )
        assert prov.attribution == "T.S. Kelso, CelesTrak (celestrak.org)"

    def test_attribution_in_json_serialization(self) -> None:
        prov = DataProvenance(
            source="celestrak",
            fetched_at=datetime(2026, 3, 26, 12, 0, 0, tzinfo=UTC),
            cache_age_seconds=60,
            is_stale=False,
            attribution="T.S. Kelso, CelesTrak (celestrak.org)",
        )
        data = prov.model_dump(mode="json")
        assert data["attribution"] == "T.S. Kelso, CelesTrak (celestrak.org)"

    def test_attribution_none_in_json_serialization(self) -> None:
        prov = DataProvenance(source="computed", is_stale=False)
        data = prov.model_dump(mode="json")
        assert data["attribution"] is None

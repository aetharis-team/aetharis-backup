"""Tests for CatalogMatcher crossmatch."""

from __future__ import annotations

import pytest

from backend.shared.external_catalogs.base import ExternalCatalogSource, ExternalMatch
from backend.shared.external_catalogs.matcher import CatalogMatcher, CrossMatchResult

pytestmark = pytest.mark.unit

# -- Helpers ------------------------------------------------------------------


def _match(name: str, ra: float, dec: float, source: str = "simbad") -> ExternalMatch:
    return ExternalMatch(
        name=name,
        ra=ra,
        dec=dec,
        magnitude=10.0,
        object_type="Star",
        source=source,
    )


class FakeSource(ExternalCatalogSource):
    def __init__(self, name: str, results: list[ExternalMatch]):
        self._name = name
        self._results = results

    @property
    def source_name(self) -> str:
        return self._name

    async def query_region(
        self,
        ra: float,
        dec: float,
        radius_deg: float = 0.05,
        limit: int = 100,
    ) -> list[ExternalMatch]:
        return self._results

    async def search_by_name(self, name: str) -> ExternalMatch | None:
        return None


# -- CrossMatchResult ---------------------------------------------------------


class TestCrossMatchResult:
    def test_fields(self):
        m = _match("Star1", 180.0, 45.0)
        r = CrossMatchResult(match=m, separation_arcsec=1.5, confidence=0.95)
        assert r.match is m
        assert r.separation_arcsec == 1.5
        assert r.confidence == 0.95


# -- CatalogMatcher.match_position -------------------------------------------


class TestMatchPosition:
    async def test_no_sources_returns_empty(self):
        matcher = CatalogMatcher(sources=[])
        results = await matcher.match_position(180.0, 45.0)
        assert results == []

    async def test_close_match(self):
        # ~0.36 arcsec offset
        source = FakeSource("test", [_match("Close", 180.0001, 45.0001)])
        matcher = CatalogMatcher(sources=[source])
        results = await matcher.match_position(180.0, 45.0)
        assert len(results) == 1
        assert results[0].confidence == 0.95
        assert results[0].separation_arcsec < 2.0

    async def test_medium_match(self):
        # ~3.6 arcsec offset
        source = FakeSource("test", [_match("Medium", 180.001, 45.0)])
        matcher = CatalogMatcher(sources=[source])
        results = await matcher.match_position(180.0, 45.0)
        assert len(results) == 1
        assert results[0].confidence == 0.70

    async def test_far_match_within_threshold(self):
        # ~7.2 arcsec offset
        source = FakeSource("test", [_match("Far", 180.002, 45.0)])
        matcher = CatalogMatcher(sources=[source])
        results = await matcher.match_position(180.0, 45.0)
        assert len(results) == 1
        assert results[0].confidence == 0.40

    async def test_beyond_threshold_excluded(self):
        # ~36 arcsec offset
        source = FakeSource("test", [_match("TooFar", 180.01, 45.0)])
        matcher = CatalogMatcher(sources=[source])
        results = await matcher.match_position(180.0, 45.0)
        assert results == []

    async def test_multiple_sources_merged(self):
        s1 = FakeSource("simbad", [_match("S1", 180.0001, 45.0001, "simbad")])
        s2 = FakeSource("vsx", [_match("V1", 180.00005, 45.00005, "vsx")])
        matcher = CatalogMatcher(sources=[s1, s2])
        results = await matcher.match_position(180.0, 45.0)
        assert len(results) == 2
        # Sorted by separation (closest first)
        assert results[0].separation_arcsec <= results[1].separation_arcsec

    async def test_sorted_by_separation(self):
        source = FakeSource(
            "test",
            [
                _match("Far", 180.001, 45.0),
                _match("Close", 180.0001, 45.0),
            ],
        )
        matcher = CatalogMatcher(sources=[source])
        results = await matcher.match_position(180.0, 45.0)
        assert results[0].match.name == "Close"
        assert results[1].match.name == "Far"


# -- CatalogMatcher.match_positions_batch ------------------------------------


class TestMatchPositionsBatch:
    async def test_batch_returns_dict(self):
        source = FakeSource("test", [_match("Star", 180.0001, 45.0001)])
        matcher = CatalogMatcher(sources=[source])
        results = await matcher.match_positions_batch(
            [(180.0, 45.0), (0.0, 0.0)],
        )
        assert isinstance(results, dict)
        assert 0 in results
        assert len(results[0]) == 1

    async def test_batch_empty_positions(self):
        matcher = CatalogMatcher(sources=[])
        results = await matcher.match_positions_batch([])
        assert results == {}

"""Tests for DiscoveryMatcher -- external catalog matching integration."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.modules.discovery_engine.matcher_integration import (
    DiscoveryMatcher,
    ExternalMatchResult,
)
from backend.shared.external_catalogs.base import ExternalMatch
from backend.shared.external_catalogs.matcher import CrossMatchResult


def _make_poi(source_id="s1", ra=180.0, dec=45.0):
    """Create a mock POI."""
    poi = MagicMock()
    poi.id = "poi-1"
    poi.source_id = source_id
    poi.ra = ra
    poi.dec = dec
    return poi


def _make_cross_result(name="HD 123", source="simbad", sep=1.5, conf=0.95):
    """Create a CrossMatchResult."""
    match = ExternalMatch(
        name=name,
        ra=180.0,
        dec=45.0,
        magnitude=8.5,
        object_type="Star",
        source=source,
    )
    return CrossMatchResult(match=match, separation_arcsec=sep, confidence=conf)


class TestMatchPOI:
    """Single POI matching."""

    @pytest.mark.anyio
    async def test_match_poi_success(self):
        matcher = AsyncMock()
        matcher.match_position = AsyncMock(
            return_value=[
                _make_cross_result("HD 123", "simbad", 1.5, 0.95),
                _make_cross_result("V* AB Aur", "vsx", 3.0, 0.70),
            ]
        )
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        poi = _make_poi()
        results = await dm.match_poi(poi)

        assert len(results) == 2
        assert isinstance(results[0], ExternalMatchResult)
        assert results[0].external_id == "simbad:HD 123"
        assert results[0].separation_arcsec == 1.5
        assert results[0].confidence == 0.95
        assert results[1].source == "vsx"

    @pytest.mark.anyio
    async def test_match_poi_no_results(self):
        matcher = AsyncMock()
        matcher.match_position = AsyncMock(return_value=[])
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        results = await dm.match_poi(_make_poi())
        assert results == []

    @pytest.mark.anyio
    async def test_match_poi_error_returns_empty(self):
        matcher = AsyncMock()
        matcher.match_position = AsyncMock(side_effect=Exception("timeout"))
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        results = await dm.match_poi(_make_poi())
        assert results == []

    @pytest.mark.anyio
    async def test_match_poi_external_id_format(self):
        matcher = AsyncMock()
        matcher.match_position = AsyncMock(
            return_value=[
                _make_cross_result("RR Lyr", "vsx", 2.0, 0.80),
            ]
        )
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        results = await dm.match_poi(_make_poi())
        assert results[0].external_id == "vsx:RR Lyr"

    @pytest.mark.anyio
    async def test_match_poi_preserves_coordinates(self):
        matcher = AsyncMock()
        match = ExternalMatch(
            name="Test",
            ra=180.5,
            dec=45.5,
            magnitude=None,
            object_type="Galaxy",
            source="simbad",
        )
        matcher.match_position = AsyncMock(
            return_value=[
                CrossMatchResult(match=match, separation_arcsec=5.0, confidence=0.70),
            ]
        )
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        results = await dm.match_poi(_make_poi())
        assert results[0].ra == 180.5
        assert results[0].dec == 45.5
        assert results[0].object_type == "Galaxy"


class TestBatchMatching:
    """Batch POI matching."""

    @pytest.mark.anyio
    async def test_batch_multiple_pois(self):
        matcher = AsyncMock()

        async def side_effect(ra, dec, **kwargs):
            if ra == 10.0:
                return [_make_cross_result("Match1", "simbad", 1.0, 0.95)]
            return []

        matcher.match_position = AsyncMock(side_effect=side_effect)
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        pois = [_make_poi("s1", 10.0, 20.0), _make_poi("s2", 50.0, 60.0)]
        results = await dm.match_pois_batch(pois)

        assert "s1" in results
        assert "s2" not in results
        assert len(results["s1"]) == 1

    @pytest.mark.anyio
    async def test_batch_empty_list(self):
        matcher = AsyncMock()
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        results = await dm.match_pois_batch([])
        assert results == {}

    @pytest.mark.anyio
    async def test_batch_all_fail_gracefully(self):
        matcher = AsyncMock()
        matcher.match_position = AsyncMock(side_effect=Exception("network"))
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        pois = [_make_poi("s1"), _make_poi("s2")]
        results = await dm.match_pois_batch(pois)
        assert results == {}

    @pytest.mark.anyio
    async def test_batch_partial_success(self):
        matcher = AsyncMock()
        call_count = 0

        async def side_effect(ra, dec, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return [_make_cross_result("Found", "simbad")]
            raise Exception("timeout")

        matcher.match_position = AsyncMock(side_effect=side_effect)
        svc = MagicMock()

        dm = DiscoveryMatcher(matcher, svc)
        pois = [_make_poi("s1"), _make_poi("s2")]
        results = await dm.match_pois_batch(pois)
        assert len(results) == 1

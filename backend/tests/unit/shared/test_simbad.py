"""Tests for SimbadCatalogSource adapter."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.external_catalogs.base import CatalogError, ExternalMatch
from backend.shared.external_catalogs.simbad import CACHE_SOURCE, SimbadCatalogSource

pytestmark = pytest.mark.unit


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="aetharis")


@pytest.fixture
def simbad(cache: RedisCache) -> SimbadCatalogSource:
    return SimbadCatalogSource(cache=cache)


# -- Helpers ------------------------------------------------------------------


def _make_simbad_table(rows: list[dict], columns: list[str] | None = None):
    """Build a mock astroquery Simbad result table."""
    mock_table = MagicMock()
    if columns is None:
        columns = list(rows[0].keys()) if rows else []
    mock_table.columns = columns
    mock_table.__len__ = lambda _self: len(rows)
    mock_table.__iter__ = lambda _self: iter([_make_row(r, columns) for r in rows])
    mock_table.__getitem__ = lambda _self, idx: _make_row(rows[idx], columns)
    return mock_table


def _make_row(data: dict, columns: list[str]):
    """Build a mock table row."""
    mock_row = MagicMock()
    mock_row.__getitem__ = lambda _self, key: data[key]
    mock_row.__contains__ = lambda _self, key: key in data
    return mock_row


# -- source_name --------------------------------------------------------------


class TestSourceName:
    def test_source_name(self, simbad: SimbadCatalogSource) -> None:
        assert simbad.source_name == "simbad"


# -- query_region -------------------------------------------------------------


class TestQueryRegion:
    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_query_region_returns_matches(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = _make_simbad_table(
            [
                {
                    "MAIN_ID": "HD 116658",
                    "RA_d": 201.298,
                    "DEC_d": -11.161,
                    "OTYPES": "Star",
                    "FLUX_V": 0.97,
                    "FLUX_B": 1.04,
                },
            ],
            columns=["MAIN_ID", "RA_d", "DEC_d", "OTYPES", "FLUX_V", "FLUX_B"],
        )

        results = await simbad.query_region(201.3, -11.2)
        assert len(results) == 1
        assert isinstance(results[0], ExternalMatch)
        assert results[0].name == "HD 116658"
        assert results[0].source == "simbad"
        assert results[0].magnitude == 0.97

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_query_region_empty(self, mock_simbad_cls, simbad: SimbadCatalogSource) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = None

        results = await simbad.query_region(180.0, 45.0)
        assert results == []

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_query_region_uses_ra_fallback(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = _make_simbad_table(
            [{"MAIN_ID": "M31", "ra": 10.685, "dec": 41.269, "OTYPE": "Galaxy"}],
            columns=["MAIN_ID", "ra", "dec", "OTYPE"],
        )

        results = await simbad.query_region(10.7, 41.3)
        assert len(results) == 1
        assert results[0].ra == 10.685
        assert results[0].object_type == "Galaxy"

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_query_region_magnitude_fallback_to_b(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = _make_simbad_table(
            [
                {
                    "MAIN_ID": "Star1",
                    "RA_d": 100.0,
                    "DEC_d": 30.0,
                    "FLUX_V": float("nan"),
                    "FLUX_B": 12.5,
                },
            ],
            columns=["MAIN_ID", "RA_d", "DEC_d", "FLUX_V", "FLUX_B"],
        )

        results = await simbad.query_region(100.0, 30.0)
        assert results[0].magnitude == 12.5

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_magnitude_band_v_when_flux_v_valid(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        """#485: magnitude_band should be 'V' when FLUX_V is valid."""
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = _make_simbad_table(
            [
                {
                    "MAIN_ID": "HD 12345",
                    "RA_d": 100.0,
                    "DEC_d": 30.0,
                    "OTYPES": "Star",
                    "FLUX_V": 8.5,
                    "FLUX_B": 9.1,
                },
            ],
            columns=["MAIN_ID", "RA_d", "DEC_d", "OTYPES", "FLUX_V", "FLUX_B"],
        )

        results = await simbad.query_region(100.0, 30.0)
        assert results[0].magnitude == 8.5
        assert results[0].extra_data is not None
        assert results[0].extra_data["magnitude_band"] == "V"

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_magnitude_band_b_when_flux_v_nan(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        """#485: magnitude_band should be 'B' when FLUX_V is NaN and FLUX_B is used."""
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = _make_simbad_table(
            [
                {
                    "MAIN_ID": "Star1",
                    "RA_d": 100.0,
                    "DEC_d": 30.0,
                    "FLUX_V": float("nan"),
                    "FLUX_B": 12.5,
                },
            ],
            columns=["MAIN_ID", "RA_d", "DEC_d", "FLUX_V", "FLUX_B"],
        )

        results = await simbad.query_region(100.0, 30.0)
        assert results[0].magnitude == 12.5
        assert results[0].extra_data is not None
        assert results[0].extra_data["magnitude_band"] == "B"

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_no_extra_data_when_no_magnitude(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        """#485: extra_data should be None when no magnitude available."""
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.return_value = _make_simbad_table(
            [{"MAIN_ID": "M31", "RA_d": 10.685, "DEC_d": 41.269, "OTYPES": "Galaxy"}],
            columns=["MAIN_ID", "RA_d", "DEC_d", "OTYPES"],
        )

        results = await simbad.query_region(10.7, 41.3)
        assert results[0].magnitude is None
        assert results[0].extra_data is None


# -- search_by_name -----------------------------------------------------------


class TestSearchByName:
    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_search_found(self, mock_simbad_cls, simbad: SimbadCatalogSource) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_object.return_value = _make_simbad_table(
            [{"MAIN_ID": "M42", "RA_d": 83.822, "DEC_d": -5.391, "OTYPES": "HII"}],
            columns=["MAIN_ID", "RA_d", "DEC_d", "OTYPES"],
        )

        result = await simbad.search_by_name("M42")
        assert result is not None
        assert result.name == "M42"
        assert result.ra == 83.822

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_search_not_found(self, mock_simbad_cls, simbad: SimbadCatalogSource) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_object.return_value = None

        result = await simbad.search_by_name("FAKE_XYZ_999")
        assert result is None


# -- Cache ---------------------------------------------------------------------


class TestSimbadCache:
    async def test_cache_hit(self, simbad: SimbadCatalogSource) -> None:
        cached_data = [
            {
                "name": "Cached",
                "ra": 1.0,
                "dec": 2.0,
                "magnitude": 10.0,
                "object_type": "Star",
                "source": "simbad",
                "extra_data": None,
            },
        ]
        await simbad._cache.set(
            CACHE_SOURCE,
            "region:1.0:2.0:0.05:100",
            cached_data,
            ttl=3600,
        )

        with patch("backend.shared.external_catalogs.simbad.SimbadQuery") as mock_cls:
            results = await simbad.query_region(1.0, 2.0, 0.05, 100)

        assert len(results) == 1
        assert results[0].name == "Cached"
        mock_cls.assert_not_called()

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_stale_fallback_on_error(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        # Pre-populate and expire
        await simbad._cache.set(
            CACHE_SOURCE,
            "region:1.0:2.0:0.05:100",
            [
                {
                    "name": "Stale",
                    "ra": 1.0,
                    "dec": 2.0,
                    "magnitude": None,
                    "object_type": "Star",
                    "source": "simbad",
                    "extra_data": None,
                }
            ],
            ttl=1,
        )
        raw_key = "aetharis:simbad:region:1.0:2.0:0.05:100"
        raw = await simbad._cache._redis.get(raw_key)
        assert raw is not None
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await simbad._cache._redis.set(raw_key, json.dumps(payload))

        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.side_effect = ConnectionError("timeout")

        results = await simbad.query_region(1.0, 2.0, 0.05, 100)
        assert len(results) == 1
        assert results[0].name == "Stale"


# -- Error handling ------------------------------------------------------------


class TestSimbadErrors:
    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_connection_error_raises_catalog_error(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_region.side_effect = ConnectionError("refused")

        with pytest.raises(CatalogError, match="refused"):
            await simbad.query_region(180.0, 45.0)

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_non_network_error_propagates(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        """Non-network exceptions propagate instead of returning None (SM-5 fix)."""
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_object.side_effect = ValueError("bad input")

        with pytest.raises(ValueError, match="bad input"):
            await simbad.search_by_name("bad")

    @patch("backend.shared.external_catalogs.simbad.SimbadQuery")
    async def test_network_error_no_stale_raises_catalog_error(
        self, mock_simbad_cls, simbad: SimbadCatalogSource
    ) -> None:
        """Network error with no stale cache raises CatalogError (SM-5 fix)."""
        mock_instance = MagicMock()
        mock_simbad_cls.return_value = mock_instance
        mock_instance.query_object.side_effect = ConnectionError("refused")

        with pytest.raises(CatalogError, match="refused"):
            await simbad.search_by_name("M42")

    async def test_network_error_stale_cache_fallback(self, simbad: SimbadCatalogSource) -> None:
        """Network error with stale cache returns stale result (SM-5 fix)."""
        await simbad._cache.set(
            CACHE_SOURCE,
            "name:M42",
            {
                "name": "M42",
                "ra": 83.822,
                "dec": -5.391,
                "magnitude": None,
                "object_type": "HII",
                "source": "simbad",
                "extra_data": None,
            },
            ttl=1,
        )
        raw_key = "aetharis:simbad:name:M42"
        raw = await simbad._cache._redis.get(raw_key)
        assert raw is not None
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await simbad._cache._redis.set(raw_key, json.dumps(payload))

        with patch("backend.shared.external_catalogs.simbad.SimbadQuery") as mock_cls:
            mock_instance = MagicMock()
            mock_cls.return_value = mock_instance
            mock_instance.query_object.side_effect = ConnectionError("timeout")

            result = await simbad.search_by_name("M42")

        assert result is not None
        assert result.name == "M42"
        assert result.ra == 83.822

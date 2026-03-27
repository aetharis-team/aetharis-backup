"""Tests for VSXCatalogSource adapter."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.external_catalogs.base import CatalogError, ExternalMatch
from backend.shared.external_catalogs.vsx import VSXCatalogSource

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
def vsx(cache: RedisCache) -> VSXCatalogSource:
    return VSXCatalogSource(cache=cache)


# -- Helpers ------------------------------------------------------------------


def _make_vizier_table(rows: list[dict], columns: list[str] | None = None):
    """Build a mock VizieR query result (list of one table)."""
    if columns is None:
        columns = list(rows[0].keys()) if rows else []
    mock_table = MagicMock()
    mock_table.columns = columns
    mock_table.__len__ = lambda _self: len(rows)
    mock_table.__iter__ = lambda _self: iter([_make_row(r) for r in rows])
    return [mock_table]


def _make_row(data: dict):
    mock_row = MagicMock()
    mock_row.__getitem__ = lambda _self, key: data[key]
    return mock_row


# -- source_name ---------------------------------------------------------------


class TestSourceName:
    def test_source_name(self, vsx: VSXCatalogSource) -> None:
        assert vsx.source_name == "vsx"


# -- query_region --------------------------------------------------------------


class TestQueryRegion:
    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_query_region_returns_matches(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 12345,
                    "RAJ2000": 286.965,
                    "DEJ2000": 42.784,
                    "Name": "RR Lyr",
                    "Type": "RRAB",
                    "max": 7.06,
                    "min": 8.12,
                    "Period": 0.5668,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"],
        )

        results = await vsx.query_region(286.9, 42.8)
        assert len(results) == 1
        assert isinstance(results[0], ExternalMatch)
        assert results[0].name == "RR Lyr"
        assert results[0].source == "vsx"
        assert results[0].object_type == "Variable Star"
        assert results[0].magnitude == 7.06
        assert results[0].extra_data is not None
        assert results[0].extra_data["variability_type"] == "RRAB"

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_query_region_empty(self, mock_vizier_cls, vsx: VSXCatalogSource) -> None:
        mock_vizier_cls.return_value.query_region.return_value = None

        results = await vsx.query_region(180.0, 45.0)
        assert results == []

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_query_region_empty_is_cached(
        self, mock_vizier_cls, vsx: VSXCatalogSource, cache: RedisCache
    ) -> None:
        mock_vizier_cls.return_value.query_region.return_value = None

        results = await vsx.query_region(180.0, 45.0, 0.05, 100)
        assert results == []

        key = vsx._cache_key("region", 180.0, 45.0, 0.05, 100)
        cached = await cache.get("vsx", key)
        assert cached == []

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_query_region_magnitude_from_min(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 99,
                    "RAJ2000": 100.0,
                    "DEJ2000": 30.0,
                    "Name": "V* Test",
                    "Type": "EA",
                    "max": float("nan"),
                    "min": 9.5,
                    "Period": 1.2,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"],
        )

        results = await vsx.query_region(100.0, 30.0)
        assert results[0].magnitude == 9.5

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_period_days_surfaced_in_extra_data(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        """#485: Period from VizieR row should be stored as period_days in extra_data."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 12345,
                    "RAJ2000": 286.965,
                    "DEJ2000": 42.784,
                    "Name": "RR Lyr",
                    "Type": "RRAB",
                    "max": 7.06,
                    "min": 8.12,
                    "Period": 0.5668,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"],
        )

        results = await vsx.query_region(286.9, 42.8)
        assert results[0].extra_data is not None
        assert results[0].extra_data["period_days"] == 0.5668

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_magnitude_max_min_surfaced_in_extra_data(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        """#485: Individual max/min magnitudes should be in extra_data."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 12345,
                    "RAJ2000": 286.965,
                    "DEJ2000": 42.784,
                    "Name": "RR Lyr",
                    "Type": "RRAB",
                    "max": 7.06,
                    "min": 8.12,
                    "Period": 0.5668,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"],
        )

        results = await vsx.query_region(286.9, 42.8)
        assert results[0].extra_data is not None
        assert results[0].extra_data["magnitude_max"] == 7.06
        assert results[0].extra_data["magnitude_min"] == 8.12

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_nan_period_not_in_extra_data(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        """#485: NaN Period should not appear in extra_data."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 99,
                    "RAJ2000": 100.0,
                    "DEJ2000": 30.0,
                    "Name": "V* NoPeriod",
                    "Type": "EA",
                    "max": 10.0,
                    "min": 11.0,
                    "Period": float("nan"),
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"],
        )

        results = await vsx.query_region(100.0, 30.0)
        assert results[0].extra_data is not None
        assert "period_days" not in results[0].extra_data

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_nan_max_not_in_extra_data(self, mock_vizier_cls, vsx: VSXCatalogSource) -> None:
        """#485: NaN magnitude max should not appear in extra_data."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 99,
                    "RAJ2000": 100.0,
                    "DEJ2000": 30.0,
                    "Name": "V* Test",
                    "Type": "EA",
                    "max": float("nan"),
                    "min": 9.5,
                    "Period": 1.2,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min", "Period"],
        )

        results = await vsx.query_region(100.0, 30.0)
        assert results[0].extra_data is not None
        assert "magnitude_max" not in results[0].extra_data
        assert results[0].extra_data["magnitude_min"] == 9.5
        assert results[0].extra_data["period_days"] == 1.2

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_absent_period_column_not_in_extra_data(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        """#495: When Period column is absent from VizieR result, period_days must not appear."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 99,
                    "RAJ2000": 100.0,
                    "DEJ2000": 30.0,
                    "Name": "V* NoPeriodCol",
                    "Type": "EA",
                    "max": 10.0,
                    "min": 11.0,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min"],
        )

        results = await vsx.query_region(100.0, 30.0)
        assert results[0].extra_data is not None
        assert "period_days" not in results[0].extra_data
        assert results[0].extra_data["magnitude_max"] == 10.0
        assert results[0].extra_data["magnitude_min"] == 11.0

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_absent_mag_columns_not_in_extra_data(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        """#495: When max/min columns are absent from VizieR result, magnitudes must not appear."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 99,
                    "RAJ2000": 100.0,
                    "DEJ2000": 30.0,
                    "Name": "V* NoMagCols",
                    "Type": "EA",
                    "Period": 1.5,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "Period"],
        )

        results = await vsx.query_region(100.0, 30.0)
        assert results[0].extra_data is not None
        assert "magnitude_max" not in results[0].extra_data
        assert "magnitude_min" not in results[0].extra_data
        assert results[0].extra_data["period_days"] == 1.5

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_all_optional_columns_absent(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        """#495: When Period, max, min are all absent, only variability_type and external_id remain."""
        mock_vizier_cls.return_value.query_region.return_value = _make_vizier_table(
            [
                {
                    "OID": 99,
                    "RAJ2000": 100.0,
                    "DEJ2000": 30.0,
                    "Name": "V* Bare",
                    "Type": "M",
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type"],
        )

        results = await vsx.query_region(100.0, 30.0)
        assert results[0].extra_data == {
            "variability_type": "M",
            "external_id": "VSX:99",
        }


# -- search_by_name ------------------------------------------------------------


class TestSearchByName:
    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_search_found(self, mock_vizier_cls, vsx: VSXCatalogSource) -> None:
        mock_vizier_cls.return_value.query_constraints.return_value = _make_vizier_table(
            [
                {
                    "OID": 1001,
                    "RAJ2000": 286.965,
                    "DEJ2000": 42.784,
                    "Name": "RR Lyr",
                    "Type": "RRAB",
                    "max": 7.06,
                    "min": 8.12,
                },
            ],
            columns=["OID", "RAJ2000", "DEJ2000", "Name", "Type", "max", "min"],
        )

        result = await vsx.search_by_name("RR Lyr")
        assert result is not None
        assert result.name == "RR Lyr"

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_search_not_found(self, mock_vizier_cls, vsx: VSXCatalogSource) -> None:
        mock_vizier_cls.return_value.query_constraints.return_value = None

        result = await vsx.search_by_name("FAKE_VAR")
        assert result is None


# -- Error handling ------------------------------------------------------------


class TestVSXErrors:
    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_network_error_raises_catalog_error(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        mock_vizier_cls.return_value.query_region.side_effect = ConnectionError(
            "connection refused"
        )

        with pytest.raises(CatalogError, match="VSX service unavailable"):
            await vsx.query_region(180.0, 45.0)

    @patch("backend.shared.external_catalogs.vsx.Vizier")
    async def test_non_network_error_propagates(
        self, mock_vizier_cls, vsx: VSXCatalogSource
    ) -> None:
        mock_vizier_cls.return_value.query_region.side_effect = TypeError("unexpected type")

        with pytest.raises(TypeError, match="unexpected type"):
            await vsx.query_region(180.0, 45.0)

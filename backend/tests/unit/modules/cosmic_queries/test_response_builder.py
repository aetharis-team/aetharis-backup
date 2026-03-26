"""Tests for paginate_dataframe -- pure function, no mocks needed."""

from __future__ import annotations

import pandas as pd

from backend.modules.cosmic_queries.response_builder import paginate_dataframe


class TestPaginateDataframe:
    """Tests for the paginate_dataframe helper."""

    def test_empty_dataframe(self) -> None:
        df = pd.DataFrame()
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result == {
            "success": True,
            "count": 0,
            "total_fetched": 0,
            "is_truncated": False,
            "has_more": False,
            "data": [],
        }

    def test_single_record(self) -> None:
        df = pd.DataFrame({"ra": [10.5], "dec": [20.3]})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["success"] is True
        assert result["count"] == 1
        assert result["total_fetched"] == 1
        assert result["is_truncated"] is False
        assert result["has_more"] is False
        assert result["data"] == [{"ra": 10.5, "dec": 20.3}]

    def test_pagination_offset_and_limit(self) -> None:
        df = pd.DataFrame({"id": list(range(20))})
        result = paginate_dataframe(df, offset=5, limit=3, max_fetch_limit=100)

        assert result["count"] == 3
        assert result["total_fetched"] == 20
        assert result["has_more"] is True
        assert result["data"] == [{"id": 5}, {"id": 6}, {"id": 7}]

    def test_offset_beyond_data(self) -> None:
        df = pd.DataFrame({"id": [1, 2, 3]})
        result = paginate_dataframe(df, offset=10, limit=5, max_fetch_limit=100)

        assert result["count"] == 0
        assert result["total_fetched"] == 3
        assert result["has_more"] is False
        assert result["data"] == []

    def test_is_truncated_when_at_limit(self) -> None:
        df = pd.DataFrame({"id": list(range(100))})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["is_truncated"] is True

    def test_not_truncated_below_limit(self) -> None:
        df = pd.DataFrame({"id": list(range(99))})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["is_truncated"] is False

    def test_fillna_replaces_nan(self) -> None:
        df = pd.DataFrame({"a": [1.0, float("nan")], "b": ["x", None]})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["data"][0]["a"] == 1.0
        assert result["data"][1]["a"] is None
        assert result["data"][1]["b"] == ""

    def test_numeric_null_preserved(self) -> None:
        """GH-475: numeric NaN must become None (JSON null), not empty string."""
        df = pd.DataFrame(
            {
                "name": ["Sirius", None, "Vega"],
                "parallax": [379.21, float("nan"), 130.23],
                "magnitude": [float("nan"), 5.37, 0.03],
                "spectral_type": ["A1V", "K0III", None],
            }
        )
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)
        data = result["data"]

        assert data[0]["parallax"] == 379.21
        assert data[1]["parallax"] is None
        assert data[0]["magnitude"] is None
        assert data[1]["magnitude"] == 5.37
        assert data[1]["name"] == ""
        assert data[2]["spectral_type"] == ""

    def test_extra_fields_passed_through(self) -> None:
        df = pd.DataFrame({"ra": [1.0]})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100, catalog="gaia")

        assert result["catalog"] == "gaia"

    def test_extra_fields_on_empty_dataframe(self) -> None:
        df = pd.DataFrame()
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100, catalog="gaia")

        assert result["catalog"] == "gaia"
        assert result["count"] == 0

    def test_limit_clips_to_available(self) -> None:
        df = pd.DataFrame({"id": [1, 2, 3]})
        result = paginate_dataframe(df, offset=0, limit=100, max_fetch_limit=1000)

        assert result["count"] == 3
        assert result["total_fetched"] == 3
        assert result["has_more"] is False

    # -- #483: has_more + is_truncated combinations ----------------------------

    def test_no_truncation_no_more_pages(self) -> None:
        """Few results, all on one page: is_truncated=False, has_more=False."""
        df = pd.DataFrame({"id": list(range(5))})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["is_truncated"] is False
        assert result["has_more"] is False

    def test_no_truncation_has_more_pages(self) -> None:
        """Pagination without VizieR truncation: is_truncated=False, has_more=True."""
        df = pd.DataFrame({"id": list(range(50))})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["is_truncated"] is False
        assert result["has_more"] is True

    def test_truncated_has_more_pages(self) -> None:
        """VizieR caps + pagination: is_truncated=True, has_more=True."""
        df = pd.DataFrame({"id": list(range(100))})
        result = paginate_dataframe(df, offset=0, limit=10, max_fetch_limit=100)

        assert result["is_truncated"] is True
        assert result["has_more"] is True

    def test_truncated_last_page(self) -> None:
        """VizieR caps but last page: is_truncated=True, has_more=False."""
        df = pd.DataFrame({"id": list(range(100))})
        result = paginate_dataframe(df, offset=90, limit=10, max_fetch_limit=100)

        assert result["is_truncated"] is True
        assert result["has_more"] is False

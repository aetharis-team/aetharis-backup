"""Tests for label_builder -- pure display label and summary builders."""

import pytest

from backend.modules.cosmic_queries.label_builder import (
    HistoryMeta,
    build_crossmatch_meta,
    build_multi_meta,
    build_single_meta,
)

pytestmark = pytest.mark.unit


class TestBuildSingleMeta:
    def test_label_format(self):
        meta = build_single_meta("gaia", ra=180.0, dec=-45.0, result_count=42)
        assert meta.display_label == "gaia @ RA=180.00 Dec=-45.00"

    def test_summary_keys(self):
        meta = build_single_meta("2mass", ra=0.0, dec=0.0, result_count=10)
        assert meta.result_summary == {"count": 10, "catalog": "2mass"}

    def test_coordinate_precision(self):
        meta = build_single_meta("gaia", ra=123.456789, dec=-67.891234, result_count=1)
        assert "RA=123.46" in meta.display_label
        assert "Dec=-67.89" in meta.display_label

    def test_returns_named_tuple(self):
        meta = build_single_meta("gaia", ra=0.0, dec=0.0, result_count=0)
        assert isinstance(meta, HistoryMeta)
        assert isinstance(meta, tuple)


class TestBuildMultiMeta:
    def test_label_with_multiple_catalogs(self):
        meta = build_multi_meta(["gaia", "2mass", "sdss"], ra=10.0, dec=20.0, result_count=100)
        assert meta.display_label == "Multi (gaia,2mass,sdss) @ RA=10.00 Dec=20.00"

    def test_label_with_single_catalog(self):
        meta = build_multi_meta(["gaia"], ra=0.0, dec=0.0, result_count=5)
        assert meta.display_label == "Multi (gaia) @ RA=0.00 Dec=0.00"

    def test_summary_contains_catalogs_list(self):
        catalogs = ["gaia", "2mass"]
        meta = build_multi_meta(catalogs, ra=0.0, dec=0.0, result_count=50)
        assert meta.result_summary == {"count": 50, "catalogs": ["gaia", "2mass"]}


class TestBuildCrossmatchMeta:
    def test_label_format(self):
        meta = build_crossmatch_meta(ra=45.0, dec=-30.0, result_count=20, max_sep_arcsec=2.0)
        assert meta.display_label == "Crossmatch @ RA=45.00 Dec=-30.00"

    def test_summary_contains_max_sep(self):
        meta = build_crossmatch_meta(ra=0.0, dec=0.0, result_count=15, max_sep_arcsec=3.5)
        assert meta.result_summary == {"count": 15, "max_sep_arcsec": 3.5}

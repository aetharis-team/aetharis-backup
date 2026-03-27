"""Tests for export_builder -- VOTable and annotated CSV generation."""

from __future__ import annotations

import csv
import io
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd
import pytest
from astropy.io.votable import parse as votable_parse

from backend.modules.cosmic_queries.export_builder import (
    build_annotated_csv,
    build_votable,
)

# -- Fixtures ----------------------------------------------------------------


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """Small Gaia-like DataFrame for testing."""
    return pd.DataFrame(
        {
            "source_id": ["123456", "789012"],
            "ra": [83.6331, 83.8221],
            "dec": [-5.3911, -5.2440],
            "parallax": [2.56, np.nan],
            "phot_g_mean_mag": [12.5, 14.3],
        }
    )


@pytest.fixture
def empty_df() -> pd.DataFrame:
    """Empty DataFrame with schema."""
    return pd.DataFrame({"ra": pd.Series(dtype="float64"), "dec": pd.Series(dtype="float64")})


def _first_table(xml_bytes: bytes):
    """Parse VOTable bytes and return the first table element."""
    buf = io.BytesIO(xml_bytes)
    vot = votable_parse(buf)
    return next(iter(vot.iter_tables()))


def _filter_lines(text: str, *, comments: bool) -> list[str]:
    """Return comment or data lines from annotated CSV output."""
    lines = text.split("\n")
    if comments:
        return [line for line in lines if line.startswith("#")]
    return [line for line in lines if not line.startswith("#") and line.strip()]


def _find_comment(text: str, prefix: str) -> str:
    """Return the first comment line matching the given prefix."""
    return next(line for line in text.split("\n") if line.startswith(prefix))


# -- VOTable tests -----------------------------------------------------------


class TestBuildVOTable:
    def test_produces_valid_xml(self, sample_df: pd.DataFrame) -> None:
        result = build_votable(sample_df, "gaia")
        root = ET.fromstring(result)
        assert root is not None

    def test_astropy_can_parse(self, sample_df: pd.DataFrame) -> None:
        result = build_votable(sample_df, "gaia")
        buf = io.BytesIO(result)
        vot = votable_parse(buf)
        tables = list(vot.iter_tables())
        assert len(tables) == 1
        table = tables[0]
        assert len(table.array) == 2

    def test_fields_have_ucd_and_unit(self, sample_df: pd.DataFrame) -> None:
        table = _first_table(build_votable(sample_df, "gaia"))
        fields_by_name = {f.name: f for f in table.fields}

        ra_field = fields_by_name["ra"]
        assert ra_field.ucd == "pos.eq.ra;meta.main"
        assert ra_field.unit == "deg"

        mag_field = fields_by_name["phot_g_mean_mag"]
        assert mag_field.ucd == "phot.mag;em.opt"
        assert mag_field.unit == "mag"

    def test_datatypes_correct(self, sample_df: pd.DataFrame) -> None:
        table = _first_table(build_votable(sample_df, "gaia"))
        fields_by_name = {f.name: f for f in table.fields}

        assert fields_by_name["ra"].datatype == "double"
        assert fields_by_name["source_id"].datatype == "char"
        assert fields_by_name["source_id"].arraysize == "*"

    def test_nan_values_masked(self, sample_df: pd.DataFrame) -> None:
        table = _first_table(build_votable(sample_df, "gaia"))
        # Second row parallax is NaN -> should be masked
        parallax_col = table.array["parallax"]
        assert parallax_col.mask[1] is np.True_

    def test_empty_dataframe(self, empty_df: pd.DataFrame) -> None:
        table = _first_table(build_votable(empty_df, "gaia"))
        assert len(table.array) == 0

    def test_unknown_catalog_still_works(self, sample_df: pd.DataFrame) -> None:
        """Columns without ColumnMeta should still produce valid VOTable."""
        table = _first_table(build_votable(sample_df, "unknown_catalog"))
        assert len(table.array) == 2
        # Fields should exist but without ucd/unit
        fields_by_name = {f.name: f for f in table.fields}
        assert fields_by_name["ra"].ucd is None or fields_by_name["ra"].ucd == ""


# -- Annotated CSV tests -----------------------------------------------------


class TestBuildAnnotatedCSV:
    def test_has_comment_lines(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        assert len(_filter_lines(result, comments=True)) == 4

    def test_source_comment(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        assert "I/355/gaiadr3" in _find_comment(result, "# source:")

    def test_date_comment(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        assert "T" in _find_comment(result, "# date:")

    def test_units_comment(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        assert "deg" in _find_comment(result, "# units:")

    def test_ucds_comment(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        assert "pos.eq.ra" in _find_comment(result, "# ucds:")

    def test_csv_data_parseable(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        data_lines = _filter_lines(result, comments=False)
        reader = csv.reader(io.StringIO("\n".join(data_lines)))
        rows = list(reader)
        # headers + 2 data rows
        assert len(rows) == 3
        assert rows[0][0] == "source_id"

    def test_nan_exported_as_empty(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "gaia")
        data_lines = _filter_lines(result, comments=False)
        reader = csv.reader(io.StringIO("\n".join(data_lines)))
        rows = list(reader)
        # Second data row, parallax column (index 3) should be empty
        assert rows[2][3] == ""

    def test_empty_dataframe(self, empty_df: pd.DataFrame) -> None:
        result = build_annotated_csv(empty_df, "gaia")
        comment_lines = _filter_lines(result, comments=True)
        data_lines = _filter_lines(result, comments=False)
        assert len(comment_lines) == 4
        # Only headers, no data rows
        assert len(data_lines) == 1

    def test_unknown_catalog_still_works(self, sample_df: pd.DataFrame) -> None:
        result = build_annotated_csv(sample_df, "unknown_catalog")
        assert "# source: unknown_catalog" in result
        assert len(_filter_lines(result, comments=False)) == 3

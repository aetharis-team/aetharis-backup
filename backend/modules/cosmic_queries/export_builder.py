"""Export builders for VOTable and annotated CSV formats.

Builds IVOA-compliant VOTable (XML) and annotated CSV files from
catalog query DataFrames, using column metadata from vizier_catalogs.
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import numpy as np
from astropy.io.votable import tree as vot

from backend.shared.data_sources.vizier_catalogs import CATALOG_INFO, CATALOGS

if TYPE_CHECKING:
    import pandas as pd


# -- dtype mapping: pandas dtype -> VOTable datatype --------------------------

_PANDAS_TO_VOTABLE: dict[str, str] = {
    "float64": "double",
    "float32": "float",
    "int64": "long",
    "int32": "int",
    "int16": "short",
    "int8": "short",
    "bool": "boolean",
    "object": "char",
    "string": "char",
    "str": "char",
}


def _votable_datatype(dtype_name: str) -> str:
    """Map a pandas dtype name to the closest VOTable datatype."""
    for key, val in _PANDAS_TO_VOTABLE.items():
        if key in dtype_name:
            return val
    return "char"


# -- VOTable builder ----------------------------------------------------------


def build_votable(df: pd.DataFrame, catalog_name: str) -> bytes:
    """Build a VOTable XML document from a DataFrame and catalog metadata.

    Returns the VOTable as UTF-8 encoded bytes.
    """
    votable = vot.VOTableFile()
    resource = vot.Resource()
    votable.resources.append(resource)

    table = vot.TableElement(votable)
    resource.tables.append(table)

    catalog_key = catalog_name.lower()
    cat_info = CATALOG_INFO.get(catalog_key)
    columns_meta = cat_info.columns if cat_info else {}
    vizier_id = CATALOGS.get(catalog_key, catalog_name)

    resource.name = vizier_id
    if cat_info:
        resource.description = cat_info.description

    # Build FIELD elements
    fields: list[vot.Field] = []
    for col_name in df.columns:
        meta = columns_meta.get(col_name)
        dtype_str = str(df[col_name].dtype)
        vot_dtype = _votable_datatype(dtype_str)

        kwargs: dict[str, str | None] = {
            "name": col_name,
            "datatype": vot_dtype,
        }
        if vot_dtype == "char":
            kwargs["arraysize"] = "*"

        if meta:
            kwargs["ucd"] = meta.ucd if meta.ucd else None
            kwargs["unit"] = meta.unit if meta.unit else None

        # Remove None values
        kwargs = {k: v for k, v in kwargs.items() if v is not None}

        field = vot.Field(votable, **kwargs)
        if meta and meta.description:
            field.description = meta.description
        fields.append(field)

    table.fields.extend(fields)

    # Build table data
    if not df.empty:
        # Create masked array for VOTable
        n_rows = len(df)

        # Build data arrays column by column
        col_arrays: list[np.ndarray[Any, Any]] = []
        mask_arrays: list[np.ndarray[Any, Any]] = []
        for col_name, field in zip(df.columns, fields, strict=True):
            series = df[col_name]
            if field.datatype in ("double", "float"):
                arr = np.array(series.values, dtype=np.float64)
                mask = np.isnan(arr)
                col_arrays.append(arr)
                mask_arrays.append(mask)
            elif field.datatype in ("long", "int", "short"):
                # Convert to float first to handle NaN, then to int with mask
                float_arr = np.array(series.values, dtype=np.float64)
                mask = np.isnan(float_arr)
                int_arr = np.where(mask, 0, float_arr).astype(np.int64)
                col_arrays.append(int_arr)
                mask_arrays.append(mask)
            else:
                # String columns
                str_arr = np.array(
                    [str(v) if v is not None and v == v else "" for v in series.values],
                    dtype=object,
                )
                mask = np.array([v is None or v != v for v in series.values])
                col_arrays.append(str_arr)
                mask_arrays.append(mask)

        # Build the table data using the VOTable API
        table.create_arrays(n_rows)
        for i, (col_name, _field) in enumerate(zip(df.columns, fields, strict=True)):
            table.array[col_name] = col_arrays[i]
            table.array.mask[col_name] = mask_arrays[i]

    buf = io.BytesIO()
    votable.to_xml(buf)
    return buf.getvalue()


# -- Annotated CSV builder ----------------------------------------------------


def build_annotated_csv(df: pd.DataFrame, catalog_name: str) -> str:
    """Build an annotated CSV string with IVOA metadata as comment lines.

    Comment lines (prefixed with #) include:
    - source: VizieR catalog ID
    - date: ISO 8601 export timestamp
    - units: comma-separated unit for each column
    - ucds: comma-separated UCD for each column
    """
    catalog_key = catalog_name.lower()
    cat_info = CATALOG_INFO.get(catalog_key)
    columns_meta = cat_info.columns if cat_info else {}
    vizier_id = CATALOGS.get(catalog_key, catalog_name)

    columns = list(df.columns)

    units = []
    ucds = []
    for col in columns:
        meta = columns_meta.get(col)
        units.append(meta.unit if meta else "")
        ucds.append(meta.ucd if meta else "")

    buf = io.StringIO()

    # Comment header lines
    buf.write(f"# source: {vizier_id}\n")
    buf.write(f"# date: {datetime.now(UTC).isoformat()}\n")
    buf.write(f"# units: {','.join(units)}\n")
    buf.write(f"# ucds: {','.join(ucds)}\n")

    # CSV data
    writer = csv.writer(buf)
    writer.writerow(columns)

    for _, row in df.iterrows():
        csv_row = []
        for col in columns:
            val = row[col]
            if val is None or (isinstance(val, float) and np.isnan(val)):
                csv_row.append("")
            else:
                csv_row.append(val)
        writer.writerow(csv_row)

    return buf.getvalue()

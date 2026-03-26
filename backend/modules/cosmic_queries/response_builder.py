"""Pure helpers for building paginated query responses from DataFrames."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pandas as pd


def paginate_dataframe(
    df: pd.DataFrame,
    offset: int,
    limit: int,
    max_fetch_limit: int,
    **extra_fields: Any,
) -> dict[str, Any]:
    """Convert a DataFrame to a paginated response dict.

    Pure function -- no I/O, no side effects.
    """
    if df.empty:
        return {
            "success": True,
            "count": 0,
            "total_fetched": 0,
            "is_truncated": False,
            "has_more": False,
            "data": [],
            **extra_fields,
        }

    total_fetched = len(df)
    is_truncated = total_fetched >= max_fetch_limit
    has_more = (offset + limit) < total_fetched
    df = df.iloc[offset : offset + limit]
    string_cols = df.select_dtypes(include=["object", "string"]).columns
    df = df.fillna(dict.fromkeys(string_cols, ""))
    records = df.to_dict(orient="records")
    records = [
        {k: None if isinstance(v, float) and v != v else v for k, v in row.items()}
        for row in records
    ]

    return {
        "success": True,
        "count": len(records),
        "total_fetched": total_fetched,
        "is_truncated": is_truncated,
        "has_more": has_more,
        "data": records,
        **extra_fields,
    }

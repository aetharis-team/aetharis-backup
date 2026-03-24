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
            "data": [],
            **extra_fields,
        }

    total_fetched = len(df)
    is_truncated = total_fetched >= max_fetch_limit
    df = df.iloc[offset : offset + limit]
    df = df.fillna("")
    records = df.to_dict(orient="records")

    return {
        "success": True,
        "count": len(records),
        "total_fetched": total_fetched,
        "is_truncated": is_truncated,
        "data": records,
        **extra_fields,
    }

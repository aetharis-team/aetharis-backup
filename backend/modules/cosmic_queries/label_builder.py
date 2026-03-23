"""Display label and result summary builders.

Stateless (no I/O, no DB, no cache).
"""

from __future__ import annotations

from typing import Any, NamedTuple


class HistoryMeta(NamedTuple):
    """Display label and result summary for query history entries."""

    display_label: str
    result_summary: dict[str, Any]


def build_single_meta(catalog_name: str, ra: float, dec: float, result_count: int) -> HistoryMeta:
    """Build metadata for a single-catalog query."""
    return HistoryMeta(
        display_label=f"{catalog_name} @ RA={ra:.2f} Dec={dec:.2f}",
        result_summary={"count": result_count, "catalog": catalog_name},
    )


def build_multi_meta(catalogs: list[str], ra: float, dec: float, result_count: int) -> HistoryMeta:
    """Build metadata for a multi-catalog query."""
    return HistoryMeta(
        display_label=f"Multi ({','.join(catalogs)}) @ RA={ra:.2f} Dec={dec:.2f}",
        result_summary={"count": result_count, "catalogs": catalogs},
    )


def build_crossmatch_meta(
    ra: float, dec: float, result_count: int, max_sep_arcsec: float
) -> HistoryMeta:
    """Build metadata for a crossmatch query."""
    return HistoryMeta(
        display_label=f"Crossmatch @ RA={ra:.2f} Dec={dec:.2f}",
        result_summary={"count": result_count, "max_sep_arcsec": max_sep_arcsec},
    )

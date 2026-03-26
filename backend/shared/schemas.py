"""Shared schemas for cross-cutting concerns (provenance, etc.)."""

from __future__ import annotations

from datetime import datetime  # noqa: TC003

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Source attribution registry
# ---------------------------------------------------------------------------

SOURCE_ATTRIBUTIONS: dict[str, str] = {
    "celestrak": "T.S. Kelso, CelesTrak (celestrak.org)",
    "vizier": "CDS/VizieR, Strasbourg Astronomical Data Centre (Ochsenbein et al. 2000)",
    "spacetrack": "18th Space Defense Squadron, US Space Force, Space-Track.org",
}


def resolve_attribution(source: str) -> str | None:
    """Return the attribution text for a data *source* identifier.

    Matches by prefix: ``"vizier:I/355/gaiadr3"`` resolves to the
    ``"vizier"`` entry.  Returns ``None`` for internal/unknown sources.
    """
    for prefix, attribution in SOURCE_ATTRIBUTIONS.items():
        if source.startswith(prefix):
            return attribution
    return None


class DataProvenance(BaseModel):
    """Data provenance metadata for FAIR4RS R1.2 compliance.

    Describes the origin, freshness, and cache status of data
    returned in API responses.
    """

    source: str = Field(
        description="Data source identifier (e.g. 'celestrak', 'vizier:I/355/gaiadr3', 'celestrak+spacetrack')"
    )
    fetched_at: datetime | None = Field(
        None,
        description="UTC timestamp when the data was originally fetched from the source",
    )
    cache_age_seconds: int | None = Field(
        None,
        description="Age of the cached data in seconds since it was fetched; None for computed results",
    )
    is_stale: bool = Field(
        description="True if the data was served from an expired (stale) cache entry"
    )
    attribution: str | None = Field(
        None,
        description="Human-readable attribution for the upstream data source",
    )


def merge_provenance(provenances: list[DataProvenance]) -> DataProvenance:
    """Merge multiple provenance records into a single worst-case summary.

    - source: sorted concatenation with '+' separator
    - fetched_at: oldest (earliest) timestamp
    - cache_age_seconds: highest value
    - is_stale: True if any source is stale
    """
    if not provenances:
        msg = "Cannot merge empty provenance list"
        raise ValueError(msg)

    if len(provenances) == 1:
        return provenances[0]

    sources = sorted({p.source for p in provenances})
    source = "+".join(sources)

    fetched_timestamps = [p.fetched_at for p in provenances if p.fetched_at is not None]
    fetched_at = min(fetched_timestamps) if fetched_timestamps else None

    cache_ages = [p.cache_age_seconds for p in provenances if p.cache_age_seconds is not None]
    cache_age_seconds = max(cache_ages) if cache_ages else None

    is_stale = any(p.is_stale for p in provenances)

    raw_attributions = [p.attribution for p in provenances if p.attribution is not None]
    unique_attributions = sorted(set(raw_attributions))
    attribution = "; ".join(unique_attributions) if unique_attributions else None

    return DataProvenance(
        source=source,
        fetched_at=fetched_at,
        cache_age_seconds=cache_age_seconds,
        is_stale=is_stale,
        attribution=attribution,
    )

"""Abstract base for external astronomical catalog adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class CatalogError(Exception):
    """External catalog service error (network, timeout, etc.)."""


def _is_network_error(exc: Exception) -> bool:
    """Check if an exception looks like a network error based on message heuristics."""
    error_msg = str(exc).lower()
    return "connection" in error_msg or "timeout" in error_msg or "refused" in error_msg


@dataclass
class ExternalMatch:
    """A single match result from an external catalog query."""

    name: str
    ra: float  # degrees
    dec: float  # degrees
    magnitude: float | None
    object_type: str  # e.g. "Star", "Variable Star", "Galaxy"
    source: str  # e.g. "simbad", "vsx"
    extra_data: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ra": self.ra,
            "dec": self.dec,
            "magnitude": self.magnitude,
            "object_type": self.object_type,
            "source": self.source,
            "extra_data": self.extra_data,
        }


class ExternalCatalogSource(ABC):
    """ABC for external catalog adapters (SIMBAD, VSX, etc.)."""

    @property
    @abstractmethod
    def source_name(self) -> str: ...

    @abstractmethod
    async def query_region(
        self,
        ra: float,
        dec: float,
        radius_deg: float = 0.05,
        limit: int = 100,
    ) -> list[ExternalMatch]: ...

    @abstractmethod
    async def search_by_name(self, name: str) -> ExternalMatch | None: ...

"""External astronomical catalog adapters (SIMBAD, VSX, etc.)."""

from backend.shared.external_catalogs.base import CatalogError, ExternalCatalogSource, ExternalMatch
from backend.shared.external_catalogs.matcher import CatalogMatcher, CrossMatchResult
from backend.shared.external_catalogs.simbad import SimbadCatalogSource
from backend.shared.external_catalogs.vsx import VSXCatalogSource

__all__ = [
    "CatalogError",
    "CatalogMatcher",
    "CrossMatchResult",
    "ExternalCatalogSource",
    "ExternalMatch",
    "SimbadCatalogSource",
    "VSXCatalogSource",
]

"""Factory for DiscoveryService -- dependency wiring.

Builds a fully-configured DiscoveryService with LLM client,
CatalogMatcher, and DiscoveryMatcher. Extracted from router.py
to keep the router as a thin HTTP adapter.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.modules.discovery_engine.matcher_integration import DiscoveryMatcher
from backend.modules.discovery_engine.service import DiscoveryService
from backend.shared.data_sources.vizier import VizierSource
from backend.shared.external_catalogs.matcher import CatalogMatcher
from backend.shared.external_catalogs.simbad import SimbadCatalogSource
from backend.shared.external_catalogs.vsx import VSXCatalogSource

if TYPE_CHECKING:
    from collections.abc import Callable

    import lmstudio as lms
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


def build_discovery_service(
    db: AsyncSession,
    cache: RedisCache,
    lms_client: lms.AsyncClient | None = None,
    on_client_lost: Callable[[], None] | None = None,
) -> DiscoveryService:
    """Build a DiscoveryService with real dependencies."""
    vizier = VizierSource(cache=cache)
    try:
        from backend.core.config import get_settings
        from backend.shared.llm.client import create_llm_client

        settings = get_settings()
        llm = create_llm_client(settings, lms_client=lms_client, on_client_lost=on_client_lost)
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        logger.warning("LLM client init failed: %s", exc, exc_info=True)
        llm = None

    catalog_matcher = CatalogMatcher(
        sources=[SimbadCatalogSource(cache=cache), VSXCatalogSource(cache=cache)]
    )
    matcher = DiscoveryMatcher(matcher=catalog_matcher)

    return DiscoveryService(db=db, cache=cache, vizier=vizier, llm=llm, matcher=matcher)

"""Factory for CatalogService -- dependency wiring.

Builds a fully-configured CatalogService with LLM client,
VizierSource, and AnomalyService factory. Extracted from router.py
to keep the router as a thin HTTP adapter.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.modules.cosmic_queries.service import CatalogService
from backend.shared.anomaly import AnomalyService
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.data_sources.vizier import VizierSource
from backend.shared.formula_provider import FormulaProvider

if TYPE_CHECKING:
    from collections.abc import Callable

    import lmstudio as lms
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)


def build_catalog_service(
    db: AsyncSession,
    cache: RedisCache,
    lms_client: lms.AsyncClient | None = None,
    on_client_lost: Callable[[], None] | None = None,
) -> CatalogService:
    """Build a CatalogService with real dependencies."""
    vizier = VizierSource(cache=cache)
    try:
        from backend.core.config import get_settings
        from backend.shared.llm.client import create_llm_client

        settings = get_settings()
        llm = create_llm_client(settings, lms_client=lms_client, on_client_lost=on_client_lost)
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        logger.warning("LLM client init failed: %s", exc, exc_info=True)
        llm = None

    async def _make_anomaly_service() -> AnomalyService:
        provider = FormulaProvider(db=db)
        await provider.load("cosmic_queries")
        return AnomalyService(formulas=provider)

    satellite_repo = SatelliteRepository(db)

    return CatalogService(
        vizier=vizier,
        cache=cache,
        db=db,
        llm=llm,
        anomaly_factory=_make_anomaly_service,
        satellite_repo=satellite_repo,
    )

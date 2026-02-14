"""Cosmic Queries module -- astronomical catalog queries and anomaly detection."""

from fastapi import APIRouter

from backend.core.base_module import BaseModule, ModuleManifest, ModuleTier
from backend.modules.cosmic_queries.router import router


class CosmicQueriesModule(BaseModule):
    """Cosmic Queries module for astronomical catalog queries."""

    manifest = ModuleManifest(
        name="cosmic_queries",
        display_name="Cosmic Queries",
        description="Astronomical catalog queries, cross-matching, and anomaly detection",
        version="0.8.0",
        tier=ModuleTier.FREE,
    )

    def get_router(self) -> APIRouter:
        return router


__all__ = ["CosmicQueriesModule"]

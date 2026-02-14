"""Discovery Engine module -- automated POI detection and classification."""

from fastapi import APIRouter

from backend.core.base_module import BaseModule, ModuleManifest, ModuleTier
from backend.modules.discovery_engine.router import router


class DiscoveryEngineModule(BaseModule):
    """Discovery Engine module for automated POI detection."""

    manifest = ModuleManifest(
        name="discovery_engine",
        display_name="Discovery Engine",
        description="Automated detection and classification of astronomical Points of Interest",
        version="0.9.0",
        tier=ModuleTier.FREE,
    )

    def get_router(self) -> APIRouter:
        return router


__all__ = ["DiscoveryEngineModule"]

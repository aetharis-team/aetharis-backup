"""Launch Risk module -- launch risk assessment and collision analysis."""

from fastapi import APIRouter

from backend.core.base_module import BaseModule, ModuleManifest, ModuleTier
from backend.modules.launch_risk.router import router


class LaunchRiskModule(BaseModule):
    """Launch Risk module for satellite launch risk assessment."""

    manifest = ModuleManifest(
        name="launch_risk",
        display_name="Launch Risk",
        description="Launch risk assessment, collision probability, and optimal window analysis",
        version="0.10.0",
        tier=ModuleTier.PREMIUM,
        public_endpoints=frozenset(["/sites", "/orbits", "/tle/categories"]),
    )

    def get_router(self) -> APIRouter:
        return router


__all__ = ["LaunchRiskModule"]

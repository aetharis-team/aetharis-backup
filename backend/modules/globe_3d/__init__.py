"""Globe 3D module -- 3D globe visualization with satellite tracking."""

from fastapi import APIRouter

from backend.core.base_module import BaseModule, ModuleManifest, ModuleTier
from backend.modules.globe_3d.router import router


class Globe3DModule(BaseModule):
    """Globe 3D module for satellite visualization and tracking."""

    manifest = ModuleManifest(
        name="globe_3d",
        display_name="Globe 3D",
        description="3D globe visualization with satellite tracking, CZML generation, and orbital data",
        version="0.11.0",
        tier=ModuleTier.PREMIUM,
    )

    def get_router(self) -> APIRouter:
        return router


__all__ = ["Globe3DModule"]

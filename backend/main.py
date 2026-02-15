"""Aetharis application factory."""

from fastapi import FastAPI

from backend.api.v1.admin import router as admin_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.formulas import router as formulas_router
from backend.core.exceptions import install_exception_handlers
from backend.core.middleware import install_middleware
from backend.core.module_registry import ModuleRegistry
from backend.modules.cosmic_queries import CosmicQueriesModule
from backend.modules.discovery_engine import DiscoveryEngineModule
from backend.modules.globe_3d import Globe3DModule
from backend.modules.launch_risk import LaunchRiskModule

registry = ModuleRegistry()
registry.register(CosmicQueriesModule())
registry.register(DiscoveryEngineModule())
registry.register(LaunchRiskModule())
registry.register(Globe3DModule())


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Aetharis",
        description="Modular space operations platform",
        version="0.18.0",
    )

    install_middleware(app, registry=registry)
    install_exception_handlers(app)

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(formulas_router, prefix="/api/v1")
    registry.mount_routes(app)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()

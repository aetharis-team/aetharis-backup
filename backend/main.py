"""Aetharis application factory."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api.v1.admin import router as admin_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.formulas import router as formulas_router
from backend.core.config import get_settings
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


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Start/stop the pipeline scheduler when the app runs."""
    settings = get_settings()
    if settings.scheduler_enabled:
        from sqlalchemy.ext.asyncio import async_sessionmaker

        from backend.core.database import create_async_engine_from_url
        from backend.core.scheduler import PipelineScheduler
        from backend.shared.cache import RedisCache

        import redis.asyncio as aioredis

        engine = create_async_engine_from_url(settings.database_url)
        session_maker = async_sessionmaker(engine, expire_on_commit=False)
        r = aioredis.from_url(settings.redis_url)
        cache = RedisCache(redis=r)

        scheduler = PipelineScheduler(
            cache=cache,
            db_session_factory=session_maker,
            settings=settings,
        )
        scheduler.start()
        app.state.scheduler = scheduler
    yield
    if hasattr(app.state, "scheduler"):
        app.state.scheduler.stop()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Aetharis",
        description="Modular space operations platform",
        version="0.19.0",
        lifespan=lifespan,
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

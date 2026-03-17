"""Aetharis application factory."""

from __future__ import annotations

from collections.abc import AsyncGenerator  # noqa: TC003 - needed at runtime
from contextlib import asynccontextmanager
from typing import Any

import lmstudio as lms
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: TC002 - needed at runtime by FastAPI

from backend.api.v1.admin import router as admin_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.debug import router as debug_router
from backend.api.v1.formulas import router as formulas_router
from backend.api.v1.status import router as status_router
from backend.core.config import get_settings
from backend.core.deps import get_db
from backend.core.exceptions import install_exception_handlers
from backend.core.health import HealthService
from backend.core.logging_config import setup_logging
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
    """Seed formulas + start/stop pipeline scheduler."""
    import logging

    from sqlalchemy.ext.asyncio import async_sessionmaker

    from backend.core.database import create_async_engine_from_url

    logger = logging.getLogger(__name__)
    settings = get_settings()

    engine = create_async_engine_from_url(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        echo=settings.debug,
    )
    session_maker = async_sessionmaker(engine, expire_on_commit=False)

    # Seed formulas on startup
    try:
        from backend.shared.formula_seed import seed_formulas

        async with session_maker() as db:
            count = await seed_formulas(db)
            if count:
                logger.info("Seeded %d formula(s)", count)
    except Exception:
        logger.warning("Formula seeding failed (DB may not be ready)")

    # LLM client (singleton WebSocket connection)
    if settings.use_local_llm:
        try:
            lms_client = lms.AsyncClient(api_host=settings.llm_local_url)
            await lms_client.__aenter__()
            app.state.lms_client = lms_client
            logger.info("LLM client connected to %s", settings.llm_local_url)
        except Exception:
            app.state.lms_client = None
            logger.warning("LLM client connection failed (LMS may not be ready)")
    else:
        app.state.lms_client = None

    # Warm up TLE cache on startup (best-effort, non-blocking for app startup)
    try:
        from backend.core.deps import get_cache
        from backend.shared.data_sources.celestrak import fetch_all_categories

        cache = await get_cache()
        satellites = await fetch_all_categories(cache)
        if satellites:
            logger.info("TLE cache warmed: %d satellites across all categories", len(satellites))
        else:
            logger.warning("TLE warmup returned no data (Celestrak may be unreachable)")
    except Exception:
        logger.warning("TLE cache warmup failed (Celestrak may be unreachable)")

    if settings.scheduler_enabled:
        import redis.asyncio as aioredis

        from backend.core.scheduler import PipelineScheduler
        from backend.shared.cache import RedisCache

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
    if hasattr(app.state, "lms_client") and app.state.lms_client:
        await app.state.lms_client.aclose()
    if hasattr(app.state, "scheduler"):
        app.state.scheduler.stop()
    await engine.dispose()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    setup_logging(app_env=settings.app_env, log_level=settings.log_level)

    docs_kwargs: dict[str, Any] = {}
    if settings.app_env == "production":
        docs_kwargs = {"docs_url": None, "redoc_url": None}

    app = FastAPI(
        title="Aetharis",
        description="Modular space operations platform",
        version="1.0.0",
        lifespan=lifespan,
        **docs_kwargs,
    )

    import redis.asyncio as aioredis

    from backend.core.usage import UsageTracker

    usage_tracker = UsageTracker(aioredis.from_url(settings.redis_url))
    install_middleware(app, registry=registry, usage_tracker=usage_tracker)
    install_exception_handlers(app)

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(formulas_router, prefix="/api/v1")
    app.include_router(status_router, prefix="/api/v1")
    if settings.app_env != "production":
        app.include_router(debug_router, prefix="/api/v1")
    registry.mount_routes(app)

    @app.get("/health/live")
    async def liveness() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def readiness(db: AsyncSession = Depends(get_db)) -> JSONResponse:
        settings = get_settings()
        result = await HealthService.readiness(db, settings.redis_url)
        status_code = 200 if result["status"] == "ok" else 503
        # Only expose component details in non-production
        if settings.app_env == "production":
            return JSONResponse(content={"status": result["status"]}, status_code=status_code)
        return JSONResponse(content=result, status_code=status_code)

    return app


app = create_app()

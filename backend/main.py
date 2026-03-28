"""Aetharis application factory."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncGenerator  # noqa: TC003 - needed at runtime
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: TC002 - needed at runtime by FastAPI

from backend.api.v1.admin import router as admin_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.debug import router as debug_router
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
from backend.modules.formulas.router import router as formulas_router
from backend.modules.globe_3d import Globe3DModule
from backend.modules.launch_risk import LaunchRiskModule

registry = ModuleRegistry()
registry.register(CosmicQueriesModule())
registry.register(DiscoveryEngineModule())
registry.register(LaunchRiskModule())
registry.register(Globe3DModule())


async def _startup_formulas(session_maker: Any, logger: logging.Logger) -> None:
    """Seed formulas on startup (fail-soft)."""
    try:
        from backend.shared.formula_seed import seed_formulas

        async with session_maker() as db:
            count = await seed_formulas(db)
            if count:
                logger.info("Seeded %d formula(s)", count)
    except Exception:
        logger.warning("Formula seeding failed (DB may not be ready)")


async def _startup_llm(settings: Any, app: FastAPI, logger: logging.Logger) -> None:
    """Initialize LLM client (fail-soft) avec support reconnexion lazy.

    Initialise les attributs de reconnexion sur app.state quel que soit le
    résultat de la première tentative de connexion.
    """
    import asyncio

    from backend.shared.llm.client import _connect_lms

    # Initialiser les attributs de reconnexion (toujours, même si LLM désactivé)
    app.state._lms_reconnect_lock = asyncio.Lock()
    app.state._lms_last_reconnect_attempt = 0.0
    app.state._lms_settings = settings

    if not settings.use_local_llm:
        app.state.lms_client = None
        return
    try:
        client = await _connect_lms(settings.llm_local_url)
        app.state.lms_client = client
        if client:
            logger.info("LLM client connected to %s", settings.llm_local_url)
        else:
            logger.warning(
                "Cannot reach LM Studio at %s (reconnexion lazy activée)",
                settings.llm_local_url,
            )
    except (ImportError, ModuleNotFoundError):
        app.state.lms_client = None
        logger.error("lmstudio SDK not installed -- run: pip install 'lmstudio>=1.5.0,<2'")


async def _startup_satellite_bootstrap(session_maker: Any, logger: logging.Logger) -> None:
    """Bootstrap satellite catalog on startup (fail-soft).

    Replaces the old _startup_satellite_cache (Redis-only warmup) with a call to
    ensure_catalog_populated which populates PostgreSQL + CZML cache on first boot.
    On subsequent restarts (DB already populated), this is a fast no-op.
    """
    try:
        from backend.core.deps import get_cache
        from backend.shared.data_sources.satellite_fetcher import ensure_catalog_populated

        cache = await get_cache()
        async with session_maker() as db:
            await ensure_catalog_populated(db, cache)
    except Exception:
        logger.warning("Satellite catalog bootstrap failed (DB or APIs may not be ready)")


async def _startup_scheduler(settings: Any, session_maker: Any, app: FastAPI) -> None:
    """Start pipeline scheduler if enabled."""
    if not settings.scheduler_enabled:
        return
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
    app.state.scheduler_redis = r


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Seed formulas, bootstrap satellite catalog, start/stop pipeline scheduler."""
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

    await _startup_formulas(session_maker, logger)
    await _startup_llm(settings, app, logger)
    await _startup_satellite_bootstrap(session_maker, logger)
    await _startup_scheduler(settings, session_maker, app)

    yield

    if hasattr(app.state, "lms_client") and app.state.lms_client:
        await app.state.lms_client.aclose()
    if hasattr(app.state, "scheduler"):
        app.state.scheduler.stop()
    if hasattr(app.state, "scheduler_redis"):
        with contextlib.suppress(TypeError):
            await app.state.scheduler_redis.aclose()
    if hasattr(app.state, "usage_redis"):
        with contextlib.suppress(TypeError):
            await app.state.usage_redis.aclose()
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

    redis_client = aioredis.from_url(settings.redis_url)
    app.state.usage_redis = redis_client
    usage_tracker = UsageTracker(redis_client)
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
        # Only expose component details in development/test
        if settings.app_env in ("development", "test"):
            return JSONResponse(content=result, status_code=status_code)
        return JSONResponse(content={"status": result["status"]}, status_code=status_code)

    return app


app = create_app()

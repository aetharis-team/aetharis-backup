"""Public status endpoint: simplified system status for authenticated users."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.health import HealthService
from backend.shared.data_sources.health import DataSourceHealthChecker

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

router = APIRouter(prefix="/status", tags=["status"])


class LLMStatusSummary(BaseModel):
    available: bool
    model: str | None


class SourceStatusSummary(BaseModel):
    name: str
    healthy: bool


class SystemStatusResponse(BaseModel):
    api: bool
    database: bool
    redis: bool
    llm: LLMStatusSummary
    sources: list[SourceStatusSummary]


@router.get("/summary", response_model=SystemStatusResponse)
async def get_status_summary(
    request: Request,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    cache: RedisCache = Depends(get_cache),
) -> SystemStatusResponse:
    """Return simplified system status for authenticated users.

    Does not expose latency, error details, or admin-level diagnostics.
    """
    from backend.core.config import get_settings

    settings = get_settings()

    # DB + Redis
    readiness = await HealthService.readiness(db, settings.redis_url)

    # LLM
    lms_client: object | None = getattr(request.app.state, "lms_client", None)
    llm_available = lms_client is not None
    llm_model: str | None = None
    if lms_client is not None:
        try:
            loaded = await lms_client.llm.list_loaded()  # type: ignore[attr-defined]  # lmstudio SDK has no type stubs; attr-defined suppressed
            if loaded:
                llm_model = getattr(loaded[0], "identifier", None) or getattr(
                    loaded[0], "model_key", None
                )
        except Exception:
            llm_available = False

    # Data sources (simplified -- no latency/errors exposed)
    checker = DataSourceHealthChecker(cache=cache)
    source_statuses = await checker.check_all()
    sources = [SourceStatusSummary(name=s.source, healthy=s.healthy) for s in source_statuses]

    return SystemStatusResponse(
        api=True,
        database=readiness["db"],
        redis=readiness["redis"],
        llm=LLMStatusSummary(available=llm_available, model=llm_model),
        sources=sources,
    )

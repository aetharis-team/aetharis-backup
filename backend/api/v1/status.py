"""Public status endpoint: simplified system status for authenticated users."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from backend.core.deps import get_cache, get_current_user, get_db
from backend.core.health import HealthService
from backend.shared.data_sources.health import DataSourceHealthChecker
from backend.shared.llm.client import create_llm_client

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.shared.cache import RedisCache

router = APIRouter(prefix="/status", tags=["status"])


class LLMStatusSummary(BaseModel):
    available: bool = Field(description="Whether the LLM backend is reachable and responsive")
    model: str | None = Field(
        None,
        description="Active model identifier reported by the LLM backend, or null if unavailable",
    )


class SourceStatusSummary(BaseModel):
    name: str = Field(description="Data source identifier (e.g. celestrak, vizier)")
    healthy: bool = Field(description="Whether the data source passed its last health check")


class SystemStatusResponse(BaseModel):
    api: bool = Field(
        description="API server is running - always true when this response is received"
    )
    database: bool = Field(description="Database connection is healthy and accepting queries")
    redis: bool = Field(description="Redis cache is reachable and operational")
    llm: LLMStatusSummary = Field(description="LLM backend availability and active model summary")
    sources: list[SourceStatusSummary] = Field(
        description="Health status of each registered external data source"
    )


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

    # LLM -- delegate to LLMClient (no direct SDK calls in router)
    lms_client = getattr(request.app.state, "lms_client", None)
    if lms_client is not None:

        def _invalidate_lms() -> None:
            request.app.state.lms_client = None

        llm_client = create_llm_client(
            settings, lms_client=lms_client, on_client_lost=_invalidate_lms
        )
        llm_status = await llm_client.get_status()
        llm_available = llm_status.get("available", False)
        llm_model: str | None = llm_status.get("model")
    else:
        llm_available = False
        llm_model = None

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

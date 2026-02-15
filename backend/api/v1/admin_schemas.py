"""Pydantic schemas for pipeline, health, and cache admin endpoints."""

from __future__ import annotations

import uuid  # noqa: TC003 - needed at runtime by Pydantic
from datetime import datetime  # noqa: TC003 - needed at runtime by Pydantic

from pydantic import BaseModel


class PipelineJobStatusResponse(BaseModel):
    job_id: str
    name: str
    next_run_time: str | None


class PipelineRunResponse(BaseModel):
    id: uuid.UUID
    source: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    records_fetched: int
    error_message: str | None
    triggered_by: str


class PipelineHistoryResponse(BaseModel):
    runs: list[PipelineRunResponse]
    total: int


class DataSourceHealthResponse(BaseModel):
    source: str
    healthy: bool
    latency_ms: float | None
    last_checked: datetime
    error: str | None = None


class CacheStatsResponse(BaseModel):
    hits: int
    misses: int
    sets: int
    key_count: int

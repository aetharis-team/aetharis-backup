"""Pydantic schemas for pipeline, health, and cache admin endpoints."""

from __future__ import annotations

import uuid  # noqa: TC003 - needed at runtime by Pydantic
from datetime import datetime  # noqa: TC003 - needed at runtime by Pydantic

from pydantic import BaseModel, Field


class PipelineJobStatusResponse(BaseModel):
    job_id: str = Field(description="Unique identifier for the scheduled pipeline job")
    name: str = Field(description="Human-readable name of the pipeline job (e.g. 'celestrak_sync')")
    next_run_time: str | None = Field(
        description="ISO 8601 date-time string of the next scheduled execution; None if the job is paused or disabled"
    )


class PipelineRunResponse(BaseModel):
    id: uuid.UUID = Field(description="Unique UUID identifier for this pipeline run record")
    source: str = Field(
        description="Data source this run fetched from (e.g. 'celestrak', 'spacetrack')"
    )
    status: str = Field(
        description="Execution status of this run: 'running', 'success', 'failed', or 'cancelled'"
    )
    started_at: datetime = Field(description="UTC date-time when this pipeline run started")
    finished_at: datetime | None = Field(
        description="UTC date-time when this pipeline run completed; None if still running"
    )
    records_fetched: int = Field(
        description="Number of orbital object records fetched and processed in this run"
    )
    error_message: str | None = Field(
        description="Error message if the run failed; None on success"
    )
    triggered_by: str = Field(
        description="Trigger source for this run: 'scheduler', 'manual', or 'api'"
    )


class PipelineHistoryResponse(BaseModel):
    runs: list[PipelineRunResponse] = Field(
        description="Ordered list of pipeline run records (most recent first)"
    )
    total: int = Field(
        description="Total number of pipeline run records available across all pages"
    )


class DataSourceHealthResponse(BaseModel):
    source: str = Field(
        description="Identifier of the data source being checked (e.g. 'celestrak', 'spacetrack')"
    )
    healthy: bool = Field(
        description="True if the data source responded successfully within the timeout threshold"
    )
    latency_ms: float | None = Field(
        description="Round-trip latency of the health check request in milliseconds; None if the check failed"
    )
    last_checked: datetime = Field(
        description="UTC date-time when this health check was last performed"
    )
    error: str | None = Field(
        None, description="Error message if the health check failed; None if healthy"
    )
    bandwidth_today_mb: float | None = Field(
        None,
        description="CelesTrak HTTP bandwidth consumed today in megabytes; None for non-CelesTrak sources",
    )


class CacheStatsResponse(BaseModel):
    hits: int = Field(
        description="Total number of cache read requests that found a valid cached value"
    )
    misses: int = Field(
        description="Total number of cache read requests that found no cached value"
    )
    sets: int = Field(description="Total number of cache write operations performed")
    key_count: int = Field(description="Current number of active keys stored in the cache")

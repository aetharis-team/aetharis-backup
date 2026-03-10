"""Tests for backend.core.pipeline_models -- TDD: written before implementation."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.pipeline_models import PipelineRun, PipelineStatus


class TestPipelineStatus:
    """PipelineStatus enum values."""

    def test_status_values(self) -> None:
        assert PipelineStatus.PENDING == "pending"
        assert PipelineStatus.RUNNING == "running"
        assert PipelineStatus.SUCCESS == "success"
        assert PipelineStatus.FAILED == "failed"

    def test_status_is_str(self) -> None:
        assert isinstance(PipelineStatus.PENDING, str)


class TestPipelineRunModel:
    """PipelineRun ORM model."""

    async def test_create_pipeline_run(self, test_session: AsyncSession) -> None:
        run = PipelineRun(
            source="spacetrack",
            status=PipelineStatus.RUNNING,
            triggered_by="scheduler",
        )
        test_session.add(run)
        await test_session.commit()
        result = await test_session.execute(select(PipelineRun))
        fetched = result.scalar_one()
        assert fetched.source == "spacetrack"
        assert fetched.status == PipelineStatus.RUNNING
        assert isinstance(fetched.id, uuid.UUID)

    async def test_default_values(self, test_session: AsyncSession) -> None:
        run = PipelineRun(
            source="celestrak",
            triggered_by="admin:user@example.com",
        )
        test_session.add(run)
        await test_session.commit()
        await test_session.refresh(run)
        assert run.status == PipelineStatus.PENDING
        assert run.records_fetched == 0
        assert run.finished_at is None
        assert run.error_message is None

    async def test_started_at_auto(self, test_session: AsyncSession) -> None:
        run = PipelineRun(
            source="vizier",
            triggered_by="scheduler",
        )
        test_session.add(run)
        await test_session.commit()
        await test_session.refresh(run)
        assert run.started_at is not None
        assert isinstance(run.started_at, datetime)

    async def test_nullable_fields(self, test_session: AsyncSession) -> None:
        run = PipelineRun(
            source="spacetrack",
            status=PipelineStatus.FAILED,
            triggered_by="scheduler",
            error_message="Connection timeout",
            finished_at=datetime.now(UTC),
            records_fetched=42,
        )
        test_session.add(run)
        await test_session.commit()
        await test_session.refresh(run)
        assert run.error_message == "Connection timeout"
        assert run.finished_at is not None
        assert run.records_fetched == 42

    async def test_source_values(self, test_session: AsyncSession) -> None:
        for source in ("spacetrack", "celestrak", "vizier"):
            run = PipelineRun(source=source, triggered_by="scheduler")
            test_session.add(run)
        await test_session.commit()
        result = await test_session.execute(select(PipelineRun))
        runs = result.scalars().all()
        assert len(runs) == 3

    def test_tablename(self) -> None:
        assert PipelineRun.__tablename__ == "pipeline_runs"

    def test_index_exists(self) -> None:
        indexes = {idx.name for idx in PipelineRun.__table__.indexes}
        assert "ix_pipeline_runs_source_started" in indexes

    def test_triggered_by_column_not_nullable(self) -> None:
        col = PipelineRun.__table__.c.triggered_by
        assert col.nullable is False

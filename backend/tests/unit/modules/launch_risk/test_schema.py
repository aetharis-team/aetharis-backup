"""Tests for launch_risk database schema -- table, columns, FK, indexes."""

import uuid

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

import backend.modules.launch_risk.models as _  # noqa: F401  register tables


@pytest.fixture
async def inspector(test_engine: AsyncEngine):
    """Return a SQLAlchemy inspector bound to the test engine."""
    async with test_engine.connect() as conn:
        insp = await conn.run_sync(lambda sync_conn: inspect(sync_conn))
        yield insp


class TestRiskAssessmentsTable:
    """lr_risk_assessments table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "lr_risk_assessments" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {
                    c["name"] for c in inspect(sync_conn).get_columns("lr_risk_assessments")
                }
            )
        expected = {
            "id",
            "user_id",
            "launch_site",
            "target_orbit",
            "launch_datetime",
            "overall_score",
            "risk_level",
            "success_probability",
            "collision_probability",
            "conjunction_events",
            "risk_factors",
            "high_risk_objects",
            "recommendations",
            "optimal_windows",
            "density_analysis",
            "created_at",
        }
        assert expected.issubset(cols)

    @pytest.mark.anyio
    async def test_auto_uuid(self, test_session: AsyncSession):
        from backend.modules.launch_risk.models import RiskAssessment

        ra = RiskAssessment(
            user_id=uuid.uuid4(),
            launch_site="cape_canaveral",
            target_orbit="leo_400",
            overall_score=25.0,
            risk_level="Medium",
            success_probability=87.5,
            collision_probability=0.001,
            conjunction_events=3,
            risk_factors={"debris_density": 10.0},
            high_risk_objects=[],
            recommendations=["Monitor conjunction events"],
            optimal_windows=[],
            density_analysis={"density": 0.005},
        )
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.id is not None
        assert isinstance(ra.id, uuid.UUID)

    @pytest.mark.anyio
    async def test_auto_created_at(self, test_session: AsyncSession):
        from backend.modules.launch_risk.models import RiskAssessment

        ra = RiskAssessment(
            user_id=uuid.uuid4(),
            launch_site="kourou",
            target_orbit="geo",
            overall_score=15.0,
            risk_level="Low",
            success_probability=92.0,
            collision_probability=0.0001,
            conjunction_events=0,
            risk_factors={},
            high_risk_objects=[],
            recommendations=[],
            optimal_windows=[],
            density_analysis={},
        )
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.created_at is not None

    @pytest.mark.anyio
    async def test_launch_datetime_nullable(self, test_session: AsyncSession):
        from backend.modules.launch_risk.models import RiskAssessment

        ra = RiskAssessment(
            user_id=uuid.uuid4(),
            launch_site="vandenberg",
            target_orbit="sso_600",
            launch_datetime=None,
            overall_score=30.0,
            risk_level="Medium",
            success_probability=85.0,
            collision_probability=0.002,
            conjunction_events=5,
            risk_factors={},
            high_risk_objects=[],
            recommendations=[],
            optimal_windows=[],
            density_analysis={},
        )
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.launch_datetime is None

    @pytest.mark.anyio
    async def test_json_columns(self, test_session: AsyncSession):
        from backend.modules.launch_risk.models import RiskAssessment

        factors = {"debris_density": 12.0, "collision_probability": 8.0}
        recs = ["Avoid peak debris hours", "Monitor conjunction"]
        ra = RiskAssessment(
            user_id=uuid.uuid4(),
            launch_site="baikonur",
            target_orbit="leo_550",
            overall_score=40.0,
            risk_level="High",
            success_probability=78.0,
            collision_probability=0.01,
            conjunction_events=10,
            risk_factors=factors,
            high_risk_objects=[{"norad_id": 25544, "name": "ISS"}],
            recommendations=recs,
            optimal_windows=[{"hour": 14, "score": 32.0}],
            density_analysis={"total_objects": 150, "density": 0.05},
        )
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.risk_factors == factors
        assert ra.recommendations == recs


class TestForeignKeys:
    """FK constraints."""

    @pytest.mark.anyio
    async def test_fk_users(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("lr_risk_assessments")
            )
        user_fks = [fk for fk in fks if fk["referred_table"] == "users"]
        assert len(user_fks) == 1

    @pytest.mark.anyio
    async def test_fk_cascade_configured(self, test_engine: AsyncEngine):
        """Verify ON DELETE CASCADE is declared on the FK (SQLite skips enforcement)."""
        from backend.modules.launch_risk.models import RiskAssessment

        table = RiskAssessment.__table__
        user_fk = next(fk for fk in table.foreign_keys if fk.column.table.name == "users")
        assert user_fk.ondelete == "CASCADE"

"""Tests for launch_risk ORM models -- CRUD, defaults, filtering."""

import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.launch_risk.models import RiskAssessment


def _make_assessment(user_id: uuid.UUID, **overrides) -> RiskAssessment:
    """Build a RiskAssessment with sensible defaults. Caller must provide a real user_id."""
    defaults = {
        "user_id": user_id,
        "launch_site": "Cape Canaveral",
        "target_orbit": "LEO (400km)",
        "overall_score": 25.0,
        "risk_level": "Medium",
        "success_probability": 87.5,
        "collision_probability": 0.001,
        "conjunction_events": 3,
        "risk_factors": {"debris_density": 10.0},
        "high_risk_objects": [],
        "recommendations": ["Monitor conjunction events"],
        "optimal_windows": [],
        "density_analysis": {"density": 0.005},
    }
    defaults.update(overrides)
    return RiskAssessment(**defaults)


class TestCRUD:
    """Insert, read, delete operations."""

    async def test_insert_and_read(self, test_session: AsyncSession, user_id: uuid.UUID) -> None:
        ra = _make_assessment(user_id)
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)

        result = await test_session.execute(
            select(RiskAssessment).where(RiskAssessment.id == ra.id)
        )
        fetched = result.scalar_one()
        assert fetched.launch_site == "Cape Canaveral"
        assert fetched.overall_score == 25.0

    async def test_delete(self, test_session: AsyncSession, user_id: uuid.UUID) -> None:
        ra = _make_assessment(user_id)
        test_session.add(ra)
        await test_session.commit()
        ra_id = ra.id

        await test_session.delete(ra)
        await test_session.commit()

        result = await test_session.execute(
            select(RiskAssessment).where(RiskAssessment.id == ra_id)
        )
        assert result.scalar_one_or_none() is None

    async def test_auto_uuid(self, test_session: AsyncSession, user_id: uuid.UUID) -> None:
        ra = _make_assessment(user_id)
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert isinstance(ra.id, uuid.UUID)

    async def test_auto_created_at(self, test_session: AsyncSession, user_id: uuid.UUID) -> None:
        ra = _make_assessment(user_id)
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.created_at is not None


class TestJSONColumns:
    """JSON column round-trip."""

    async def test_risk_factors_roundtrip(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        factors = {
            "debris_density": 12.5,
            "collision_probability": 8.0,
            "conjunction_events": 6.0,
            "orbital_congestion": 3.5,
            "temporal": 6.0,
        }
        ra = _make_assessment(user_id, risk_factors=factors)
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.risk_factors == factors

    async def test_recommendations_roundtrip(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        recs = ["Avoid peak debris", "Monitor conjunction", "Prepare avoidance"]
        ra = _make_assessment(user_id, recommendations=recs)
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.recommendations == recs

    async def test_high_risk_objects_roundtrip(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        objects = [
            {"norad_id": 25544, "name": "ISS", "distance_km": 5.2},
            {"norad_id": 48274, "name": "STARLINK-2305", "distance_km": 12.1},
        ]
        ra = _make_assessment(user_id, high_risk_objects=objects)
        test_session.add(ra)
        await test_session.commit()
        await test_session.refresh(ra)
        assert ra.high_risk_objects == objects


class TestFiltering:
    """Query filtering."""

    async def test_filter_by_user(
        self, test_session: AsyncSession, user_id: uuid.UUID, make_user: Callable
    ) -> None:
        other_uid = await make_user()
        test_session.add(_make_assessment(user_id, launch_site="Kourou (CSG)"))
        test_session.add(_make_assessment(user_id, launch_site="Vandenberg"))
        test_session.add(_make_assessment(other_uid, launch_site="Baikonur"))
        await test_session.commit()

        result = await test_session.execute(
            select(RiskAssessment).where(RiskAssessment.user_id == user_id)
        )
        rows = result.scalars().all()
        assert len(rows) == 2

    async def test_filter_by_site_and_orbit(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        test_session.add(_make_assessment(user_id, launch_site="Kourou (CSG)", target_orbit="GEO"))
        test_session.add(
            _make_assessment(user_id, launch_site="Kourou (CSG)", target_orbit="LEO (400km)")
        )
        test_session.add(
            _make_assessment(user_id, launch_site="Vandenberg", target_orbit="SSO (600km)")
        )
        await test_session.commit()

        result = await test_session.execute(
            select(RiskAssessment).where(
                RiskAssessment.launch_site == "Kourou (CSG)",
                RiskAssessment.target_orbit == "GEO",
            )
        )
        rows = result.scalars().all()
        assert len(rows) == 1
        assert rows[0].target_orbit == "GEO"

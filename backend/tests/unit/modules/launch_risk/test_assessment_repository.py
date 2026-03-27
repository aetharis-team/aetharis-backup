"""Tests for backend.modules.launch_risk.assessment_repository -- CRUD operations."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import NotFoundError
from backend.modules.launch_risk.assessment_repository import AssessmentRepository

pytestmark = pytest.mark.unit


def _sample_result() -> dict:
    """Minimal valid risk assessment result dict."""
    return {
        "overall_risk_score": 42.5,
        "risk_level": "moderate",
        "success_probability": 0.85,
        "collision_probability": 0.001,
        "conjunction_events": 3,
        "risk_factors": {"orbital_density": 0.7},
        "high_risk_objects": [],
        "recommendations": ["Monitor conjunction at T-2h"],
        "optimal_windows": [],
        "density_analysis": {},
    }


@pytest.fixture
async def assessment_repo(test_session: AsyncSession) -> AssessmentRepository:
    return AssessmentRepository(test_session)


# -- save + list ---------------------------------------------------------------


class TestSaveAndList:
    async def test_save_returns_assessment(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        ra = await assessment_repo.save(
            result=_sample_result(),
            user_id=user_id,
            launch_site="Kourou",
            target_orbit="LEO 400",
        )
        assert ra.id is not None
        assert ra.launch_site == "Kourou"
        assert ra.overall_score == 42.5

    async def test_list_returns_paginated(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        for _ in range(3):
            await assessment_repo.save(
                result=_sample_result(),
                user_id=user_id,
                launch_site="Kourou",
                target_orbit="LEO 400",
            )
        rows, total = await assessment_repo.list(user_id, limit=2, offset=0)
        assert total == 3
        assert len(rows) == 2

    async def test_list_empty(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        rows, total = await assessment_repo.list(user_id)
        assert total == 0
        assert rows == []


# -- get -----------------------------------------------------------------------


class TestGet:
    async def test_get_existing(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        saved = await assessment_repo.save(
            result=_sample_result(),
            user_id=user_id,
            launch_site="Kourou",
            target_orbit="LEO 400",
        )
        fetched = await assessment_repo.get(str(saved.id), user_id)
        assert fetched.id == saved.id

    async def test_get_invalid_uuid_raises_not_found(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        with pytest.raises(NotFoundError, match="Invalid assessment ID"):
            await assessment_repo.get("not-a-uuid", user_id)

    async def test_get_nonexistent_raises_not_found(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        with pytest.raises(NotFoundError, match="Assessment not found"):
            await assessment_repo.get(str(uuid.uuid4()), user_id)


# -- delete --------------------------------------------------------------------


class TestDelete:
    async def test_delete_existing(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        saved = await assessment_repo.save(
            result=_sample_result(),
            user_id=user_id,
            launch_site="Kourou",
            target_orbit="LEO 400",
        )
        await assessment_repo.delete(str(saved.id), user_id)

        with pytest.raises(NotFoundError):
            await assessment_repo.get(str(saved.id), user_id)

    async def test_delete_invalid_uuid_raises_not_found(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        with pytest.raises(NotFoundError, match="Invalid assessment ID"):
            await assessment_repo.delete("garbage", user_id)

    async def test_delete_nonexistent_raises_not_found(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID
    ) -> None:
        with pytest.raises(NotFoundError, match="Assessment not found"):
            await assessment_repo.delete(str(uuid.uuid4()), user_id)

    async def test_delete_other_user_raises_not_found(
        self, assessment_repo: AssessmentRepository, user_id: uuid.UUID, make_user
    ) -> None:
        """Cannot delete another user's assessment."""
        saved = await assessment_repo.save(
            result=_sample_result(),
            user_id=user_id,
            launch_site="Kourou",
            target_orbit="LEO 400",
        )
        other_uid = await make_user("other@test.com")
        with pytest.raises(NotFoundError, match="Assessment not found"):
            await assessment_repo.delete(str(saved.id), other_uid)

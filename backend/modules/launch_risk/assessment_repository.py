"""Repository for RiskAssessment CRUD operations."""

from __future__ import annotations

import logging
import uuid as uuid_mod
from typing import TYPE_CHECKING, Any

from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select

from backend.core.exceptions import NotFoundError
from backend.modules.launch_risk.models import RiskAssessment

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class AssessmentRepository:
    """Async CRUD repository for risk assessment entries."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list(
        self, user_id: Any, *, limit: int = 20, offset: int = 0
    ) -> tuple[list[RiskAssessment], int]:
        """List past risk assessments for a user. Returns (rows, total)."""
        count_q = (
            select(func.count())
            .select_from(RiskAssessment)
            .where(RiskAssessment.user_id == user_id)
        )
        total = (await self._db.execute(count_q)).scalar() or 0

        q = (
            select(RiskAssessment)
            .where(RiskAssessment.user_id == user_id)
            .order_by(RiskAssessment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._db.execute(q)).scalars().all()
        return list(rows), total

    async def get(self, assessment_id: str, user_id: Any) -> RiskAssessment:
        """Get a specific past assessment by ID."""
        try:
            uid = uuid_mod.UUID(assessment_id)
        except ValueError as exc:
            raise NotFoundError("Invalid assessment ID") from exc

        q = select(RiskAssessment).where(
            RiskAssessment.id == uid, RiskAssessment.user_id == user_id
        )
        row = (await self._db.execute(q)).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Assessment not found")
        return row

    async def delete(self, assessment_id: str, user_id: Any) -> None:
        """Delete a past assessment."""
        try:
            uid = uuid_mod.UUID(assessment_id)
        except ValueError as exc:
            raise NotFoundError("Invalid assessment ID") from exc

        q = sql_delete(RiskAssessment).where(
            RiskAssessment.id == uid, RiskAssessment.user_id == user_id
        )
        result = await self._db.execute(q)
        await self._db.commit()
        if result.rowcount == 0:  # type: ignore[attr-defined]  # SQLAlchemy CursorResult always has rowcount
            raise NotFoundError("Assessment not found")

    async def save(
        self,
        *,
        result: dict[str, Any],
        user_id: Any,
        launch_site: str,
        target_orbit: str,
        launch_datetime: str | None = None,
        data_warnings: Sequence[str] | None = None,
    ) -> RiskAssessment:
        """Persist a risk assessment result to DB."""
        ra = RiskAssessment(
            user_id=user_id,
            launch_site=launch_site,
            target_orbit=target_orbit,
            launch_datetime=launch_datetime,
            overall_score=result["overall_risk_score"],
            risk_level=result["risk_level"],
            success_probability=result["success_probability"],
            collision_probability=result["collision_probability"],
            conjunction_events=result["conjunction_events"],
            risk_factors=result["risk_factors"],
            high_risk_objects=result.get("high_risk_objects", []),
            recommendations=result["recommendations"],
            optimal_windows=result.get("optimal_windows", []),
            density_analysis=result.get("density_analysis", {}),
            data_warnings=data_warnings or [],
        )
        self._db.add(ra)
        await self._db.commit()
        await self._db.refresh(ra)
        return ra

"""ORM models for the Launch Risk module."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base


class RiskAssessment(Base):
    """Persisted launch risk assessment result."""

    __tablename__ = "lr_risk_assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    launch_site: Mapped[str] = mapped_column(String(100), nullable=False)
    target_orbit: Mapped[str] = mapped_column(String(100), nullable=False)
    launch_datetime: Mapped[str | None] = mapped_column(String(50), nullable=True)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    success_probability: Mapped[float] = mapped_column(Float, nullable=False)
    collision_probability: Mapped[float] = mapped_column(Float, nullable=False)
    conjunction_events: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_factors: Mapped[dict] = mapped_column(JSON, nullable=False)
    high_risk_objects: Mapped[list] = mapped_column(JSON, nullable=False)
    recommendations: Mapped[list] = mapped_column(JSON, nullable=False)
    optimal_windows: Mapped[list] = mapped_column(JSON, nullable=False)
    density_analysis: Mapped[dict] = mapped_column(JSON, nullable=False)
    data_warnings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

"""ORM model for local satellite catalog storage."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base
from backend.shared.data_sources.celestrak import Satellite


class SatelliteCatalog(Base):
    """Local satellite catalog stored in PostgreSQL."""

    __tablename__ = "shared_satellite_catalog"
    __table_args__ = (
        UniqueConstraint("norad_id", name="uq_satellite_catalog_norad_id"),
        Index("ix_satellite_catalog_categories_gin", "categories", postgresql_using="gin"),
        Index("ix_satellite_catalog_object_type", "object_type"),
        Index("ix_satellite_catalog_epoch", "epoch"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    norad_id: Mapped[int] = mapped_column(nullable=False)
    object_name: Mapped[str] = mapped_column(Text, nullable=False)
    object_id: Mapped[str] = mapped_column(Text, nullable=False)
    epoch: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    omm_fields: Mapped[dict] = mapped_column(JSONB, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    object_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    @classmethod
    def from_satellite(
        cls, sat: Satellite, *, source: str, categories: list[str]
    ) -> SatelliteCatalog:
        """Convert a Satellite dataclass to a SatelliteCatalog ORM instance."""
        return cls(
            norad_id=sat.norad_id,
            object_name=sat.name,
            object_id=sat.intl_designator,
            epoch=sat.epoch,
            omm_fields=sat.omm,
            source=source,
            categories=categories,
            object_type=sat.omm.get("OBJECT_TYPE"),
        )

    def to_satellite(self) -> Satellite:
        """Convert back to a Satellite dataclass for downstream propagation code."""
        omm = self.omm_fields
        if self.object_type and "OBJECT_TYPE" not in omm:
            omm = {**omm, "OBJECT_TYPE": self.object_type}
        return Satellite(
            name=self.object_name,
            norad_id=self.norad_id,
            intl_designator=self.object_id,
            omm=omm,
            epoch=self.epoch,
        )

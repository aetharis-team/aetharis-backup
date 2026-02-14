"""ORM models for the Globe 3D module."""

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base


class SavedView(Base):
    """A saved 3D globe camera view for a user."""

    __tablename__ = "g3d_saved_views"

    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_g3d_saved_view_user_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    camera_position: Mapped[dict] = mapped_column(JSON, nullable=False)
    camera_orientation: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tracked_object_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    filters: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True
    )


class TrackedObject(Base):
    """A satellite tracked by a user on the 3D globe."""

    __tablename__ = "g3d_tracked_objects"

    __table_args__ = (
        UniqueConstraint("user_id", "norad_id", name="uq_g3d_tracked_object_user_norad"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    norad_id: Mapped[int] = mapped_column(Integer, nullable=False)
    custom_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    custom_color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_favorite: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

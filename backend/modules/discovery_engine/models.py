"""ORM models for the Discovery Engine module."""

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


class DiscoveryRule(Base):
    """A configurable rule for detecting Points of Interest."""

    __tablename__ = "de_discovery_rules"

    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_de_rule_user_name"),
        # F-139: partial unique index for preset names (user_id IS NULL)
        # must be created via Alembic migration (PostgreSQL-only, not supported by SQLite)
        # TODO(F-375): regression test for migration 010 partial index in test_migrations.py
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    conditions: Mapped[dict] = mapped_column(JSON, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=sa.true(), nullable=False
    )
    is_preset: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false(), nullable=False
    )
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True
    )

    pois: Mapped[list["POI"]] = relationship(back_populates="rule", lazy="select")


class POI(Base):
    """A Point of Interest discovered by rule evaluation."""

    __tablename__ = "de_pois"

    __table_args__ = (
        UniqueConstraint("source_id", "rule_id", "user_id", name="uq_de_poi_source_rule_user"),
        Index("ix_de_pois_user_status_score", "user_id", "status", sa.text("score DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("de_discovery_rules.id", ondelete="CASCADE"), nullable=False
    )
    rule_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="new", nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ra: Mapped[float] = mapped_column(Float, nullable=False)
    dec: Mapped[float] = mapped_column(Float, nullable=False)
    source_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    anomalies: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    region: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True
    )

    rule: Mapped[DiscoveryRule] = relationship(back_populates="pois", lazy="select")
    external_matches: Mapped[list["POIExternalMatch"]] = relationship(
        back_populates="poi", cascade="all, delete-orphan", lazy="selectin"
    )


class ExternalPOI(Base):
    """A known object from an external catalog (SIMBAD, VSX, etc.)."""

    __tablename__ = "de_external_pois"

    __table_args__ = (
        UniqueConstraint("external_id", "user_id", name="uq_de_external_poi_id_user"),
        Index("ix_de_external_pois_user_ra_dec", "user_id", "ra", "dec"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    object_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ra: Mapped[float] = mapped_column(Float, nullable=False)
    dec: Mapped[float] = mapped_column(Float, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    properties: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    magnitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    variability_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    discovery_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True
    )

    matches: Mapped[list["POIExternalMatch"]] = relationship(
        back_populates="external_poi", cascade="all, delete-orphan", lazy="selectin"
    )


class POIExternalMatch(Base):
    """Link between a POI and an external catalog match."""

    __tablename__ = "de_poi_external_matches"

    __table_args__ = (
        UniqueConstraint("poi_id", "external_poi_id", name="uq_de_match_poi_external"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    poi_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("de_pois.id", ondelete="CASCADE"), nullable=False
    )
    external_poi_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("de_external_pois.id", ondelete="CASCADE"), nullable=False
    )
    separation_arcsec: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    poi: Mapped[POI] = relationship(back_populates="external_matches", lazy="selectin")
    external_poi: Mapped[ExternalPOI] = relationship(back_populates="matches", lazy="selectin")

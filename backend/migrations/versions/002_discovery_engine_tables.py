"""Add discovery_engine tables (de_discovery_rules, de_pois, de_external_pois, de_poi_external_matches).

Revision ID: 002
Revises: 001
Create Date: 2026-02-14
"""

import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "de_discovery_rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("priority", sa.String(20), server_default="medium", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("is_preset", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "name", name="uq_de_rule_user_name"),
    )

    op.create_table(
        "de_pois",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("source_id", sa.String(100), nullable=False),
        sa.Column("rule_id", sa.Uuid(), sa.ForeignKey("de_discovery_rules.id"), nullable=False),
        sa.Column("rule_name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), server_default="new", nullable=False),
        sa.Column("score", sa.Float(), server_default="0", nullable=False),
        sa.Column("ra", sa.Float(), nullable=False),
        sa.Column("dec", sa.Float(), nullable=False),
        sa.Column("source_data", sa.JSON(), nullable=False),
        sa.Column("anomalies", sa.JSON(), nullable=False),
        sa.Column("interpretation", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("region", sa.String(200), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("source_id", "rule_id", "user_id", name="uq_de_poi_source_rule_user"),
    )
    op.create_index(
        "ix_de_pois_user_status_score",
        "de_pois",
        ["user_id", "status", sa.text("score DESC")],
    )

    op.create_table(
        "de_external_pois",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("external_id", sa.String(200), nullable=False),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("object_type", sa.String(100), nullable=True),
        sa.Column("ra", sa.Float(), nullable=False),
        sa.Column("dec", sa.Float(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("aliases", sa.JSON(), nullable=False),
        sa.Column("properties", sa.JSON(), nullable=False),
        sa.Column("magnitude", sa.Float(), nullable=True),
        sa.Column("variability_type", sa.String(100), nullable=True),
        sa.Column("discovery_date", sa.String(50), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("external_id", "user_id", name="uq_de_external_poi_id_user"),
    )

    op.create_table(
        "de_poi_external_matches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "poi_id", sa.Uuid(), sa.ForeignKey("de_pois.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "external_poi_id",
            sa.Uuid(),
            sa.ForeignKey("de_external_pois.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("separation_arcsec", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("poi_id", "external_poi_id", name="uq_de_match_poi_external"),
    )


def downgrade() -> None:
    op.drop_table("de_poi_external_matches")
    op.drop_table("de_external_pois")
    op.drop_index("ix_de_pois_user_status_score", table_name="de_pois")
    op.drop_table("de_pois")
    op.drop_table("de_discovery_rules")

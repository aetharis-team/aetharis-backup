"""Add launch_risk table (lr_risk_assessments).

Revision ID: 003
Revises: 002
Create Date: 2026-02-14
"""

import sqlalchemy as sa
from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lr_risk_assessments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("launch_site", sa.String(100), nullable=False),
        sa.Column("target_orbit", sa.String(100), nullable=False),
        sa.Column("launch_datetime", sa.String(50), nullable=True),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("success_probability", sa.Float(), nullable=False),
        sa.Column("collision_probability", sa.Float(), nullable=False),
        sa.Column("conjunction_events", sa.Integer(), nullable=False),
        sa.Column("risk_factors", sa.JSON(), nullable=False),
        sa.Column("high_risk_objects", sa.JSON(), nullable=False),
        sa.Column("recommendations", sa.JSON(), nullable=False),
        sa.Column("optimal_windows", sa.JSON(), nullable=False),
        sa.Column("density_analysis", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_lr_risk_assessments_user_id",
        "lr_risk_assessments",
        ["user_id"],
    )
    op.create_index(
        "ix_lr_risk_assessments_site_orbit",
        "lr_risk_assessments",
        ["launch_site", "target_orbit"],
    )


def downgrade() -> None:
    op.drop_index("ix_lr_risk_assessments_site_orbit", table_name="lr_risk_assessments")
    op.drop_index("ix_lr_risk_assessments_user_id", table_name="lr_risk_assessments")
    op.drop_table("lr_risk_assessments")

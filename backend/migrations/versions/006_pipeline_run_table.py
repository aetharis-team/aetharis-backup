"""Add pipeline_runs table for data-pipeline execution tracking.

Revision ID: 006
Revises: 005
Create Date: 2026-02-15
"""

import sqlalchemy as sa
from alembic import op

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_fetched", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("triggered_by", sa.String(200), nullable=False),
    )
    op.create_index(
        "ix_pipeline_runs_source_started",
        "pipeline_runs",
        ["source", "started_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_pipeline_runs_source_started", table_name="pipeline_runs")
    op.drop_table("pipeline_runs")

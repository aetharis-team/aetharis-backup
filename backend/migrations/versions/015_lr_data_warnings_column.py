"""Add data_warnings JSON column to lr_risk_assessments.

Persists data quality warnings alongside assessment results so they
are available when viewing assessment history (fixes #165).

Revision ID: 015
Revises: 014
Create Date: 2026-03-23
"""

import sqlalchemy as sa
from alembic import op

revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "lr_risk_assessments",
        sa.Column(
            "data_warnings",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
    )
    op.alter_column("lr_risk_assessments", "data_warnings", server_default=None)


def downgrade() -> None:
    op.drop_column("lr_risk_assessments", "data_warnings")

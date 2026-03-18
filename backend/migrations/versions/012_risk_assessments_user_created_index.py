"""Add composite index on (user_id, created_at DESC) for lr_risk_assessments.

Covers the ORDER BY created_at DESC query pattern in
RiskService.list_assessments (service.py:139-145).

Revision ID: 012
Revises: 011
Create Date: 2026-03-18
"""

import sqlalchemy as sa
from alembic import op

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_lr_risk_assessments_user_created",
        "lr_risk_assessments",
        ["user_id", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("ix_lr_risk_assessments_user_created", table_name="lr_risk_assessments")

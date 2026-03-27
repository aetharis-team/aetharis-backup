"""Add is_archived column and composite index to cq_query_history.

Revision ID: 008
Revises: 007
"""

import sqlalchemy as sa
from alembic import op

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "cq_query_history",
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index(
        "idx_cq_history_user_archived_created",
        "cq_query_history",
        ["user_id", "is_archived", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_cq_history_user_archived_created", table_name="cq_query_history")
    op.drop_column("cq_query_history", "is_archived")

"""Add RGPD consent and deletion fields to users table.

Revision ID: 007
Revises: 006
"""

import sqlalchemy as sa
from alembic import op

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users", sa.Column("newsletter_opt_in", sa.Boolean(), nullable=False, server_default="0")
    )
    op.add_column(
        "users", sa.Column("deletion_requested_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("users", "deletion_requested_at")
    op.drop_column("users", "newsletter_opt_in")
    op.drop_column("users", "consented_at")

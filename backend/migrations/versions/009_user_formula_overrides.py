"""Add shared_user_formula_overrides table for per-user formula parameter overrides.

Revision ID: 009
Revises: 008
"""

import sqlalchemy as sa
from alembic import op

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shared_user_formula_overrides",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("formula_key", sa.String(150), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "formula_key", name="uq_user_formula_override"),
    )
    op.create_index("ix_ufo_user_id", "shared_user_formula_overrides", ["user_id"])
    op.create_index("ix_ufo_formula_key", "shared_user_formula_overrides", ["formula_key"])


def downgrade() -> None:
    op.drop_index("ix_ufo_formula_key", table_name="shared_user_formula_overrides")
    op.drop_index("ix_ufo_user_id", table_name="shared_user_formula_overrides")
    op.drop_table("shared_user_formula_overrides")

"""Add shared formula tables (shared_formulas, shared_formula_versions).

Revision ID: 005
Revises: 004
Create Date: 2026-02-14
"""

import sqlalchemy as sa
from alembic import op

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shared_formulas",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("key", sa.String(150), unique=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("expression", sa.String(500), nullable=False),
        sa.Column("parameters", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("latex", sa.Text(), server_default="", nullable=False),
        sa.Column("category", sa.String(100), server_default="", nullable=False),
        sa.Column("validity_range_min", sa.Float(), nullable=True),
        sa.Column("validity_range_max", sa.Float(), nullable=True),
        sa.Column("source", sa.Text(), server_default="", nullable=False),
        sa.Column("module", sa.String(50), nullable=False),
        sa.Column(
            "is_system",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_shared_formulas_key", "shared_formulas", ["key"])
    op.create_index("ix_shared_formulas_module", "shared_formulas", ["module"])
    op.create_index("ix_shared_formulas_category", "shared_formulas", ["category"])

    op.create_table(
        "shared_formula_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "formula_id",
            sa.Uuid(),
            sa.ForeignKey("shared_formulas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("expression", sa.String(500), nullable=False),
        sa.Column("parameters", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("latex", sa.Text(), server_default="", nullable=False),
        sa.Column("change_summary", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "changed_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("formula_id", "version", name="uq_formula_version"),
    )
    op.create_index(
        "ix_shared_formula_versions_formula_id",
        "shared_formula_versions",
        ["formula_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_shared_formula_versions_formula_id",
        table_name="shared_formula_versions",
    )
    op.drop_table("shared_formula_versions")
    op.drop_index("ix_shared_formulas_category", table_name="shared_formulas")
    op.drop_index("ix_shared_formulas_module", table_name="shared_formulas")
    op.drop_index("ix_shared_formulas_key", table_name="shared_formulas")
    op.drop_table("shared_formulas")

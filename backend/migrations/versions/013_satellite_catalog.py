"""Add shared_satellite_catalog table for local satellite storage.

Revision ID: 013
Revises: 012
Create Date: 2026-03-21
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shared_satellite_catalog",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("norad_id", sa.Integer(), nullable=False),
        sa.Column("object_name", sa.Text(), nullable=False),
        sa.Column("object_id", sa.Text(), nullable=False),
        sa.Column("epoch", sa.DateTime(timezone=True), nullable=True),
        sa.Column("omm_fields", JSONB(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("categories", ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("object_type", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("norad_id", name="uq_satellite_catalog_norad_id"),
    )
    op.create_index(
        "ix_satellite_catalog_categories_gin",
        "shared_satellite_catalog",
        ["categories"],
        postgresql_using="gin",
    )
    op.create_index(
        "ix_satellite_catalog_object_type",
        "shared_satellite_catalog",
        ["object_type"],
    )
    op.create_index(
        "ix_satellite_catalog_epoch",
        "shared_satellite_catalog",
        ["epoch"],
    )


def downgrade() -> None:
    op.drop_index("ix_satellite_catalog_epoch", table_name="shared_satellite_catalog")
    op.drop_index("ix_satellite_catalog_object_type", table_name="shared_satellite_catalog")
    op.drop_index("ix_satellite_catalog_categories_gin", table_name="shared_satellite_catalog")
    op.drop_table("shared_satellite_catalog")

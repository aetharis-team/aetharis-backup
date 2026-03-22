"""Add composite index (user_id, ra, dec) on de_external_pois for spatial queries filtered by user.

Revision ID: 014
Revises: 013
Create Date: 2026-03-22
"""

from alembic import op

revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_de_external_pois_user_ra_dec",
        "de_external_pois",
        ["user_id", "ra", "dec"],
    )


def downgrade() -> None:
    op.drop_index("ix_de_external_pois_user_ra_dec", table_name="de_external_pois")

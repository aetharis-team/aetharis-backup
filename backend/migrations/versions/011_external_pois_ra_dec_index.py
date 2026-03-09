"""Add composite index on (ra, dec) for de_external_pois to speed up spatial bounding-box queries.

Revision ID: 011
Revises: 010
Create Date: 2026-03-09
"""

from alembic import op

revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_de_external_pois_ra_dec",
        "de_external_pois",
        ["ra", "dec"],
    )


def downgrade() -> None:
    op.drop_index("ix_de_external_pois_ra_dec", table_name="de_external_pois")

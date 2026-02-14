"""Add globe_3d tables (g3d_saved_views, g3d_tracked_objects).

Revision ID: 004
Revises: 003
Create Date: 2026-02-14
"""

import sqlalchemy as sa
from alembic import op

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "g3d_saved_views",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("camera_position", sa.JSON(), nullable=False),
        sa.Column("camera_orientation", sa.JSON(), nullable=True),
        sa.Column("tracked_object_ids", sa.JSON(), nullable=True),
        sa.Column("filters", sa.JSON(), nullable=True),
        sa.Column(
            "is_default",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "name", name="uq_g3d_saved_view_user_name"),
    )
    op.create_index(
        "ix_g3d_saved_views_user_id",
        "g3d_saved_views",
        ["user_id"],
    )

    op.create_table(
        "g3d_tracked_objects",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("norad_id", sa.Integer(), nullable=False),
        sa.Column("custom_label", sa.String(100), nullable=True),
        sa.Column("custom_color", sa.String(7), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "is_favorite",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "norad_id", name="uq_g3d_tracked_object_user_norad"),
    )
    op.create_index(
        "ix_g3d_tracked_objects_user_id",
        "g3d_tracked_objects",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_g3d_tracked_objects_user_id", table_name="g3d_tracked_objects")
    op.drop_table("g3d_tracked_objects")
    op.drop_index("ix_g3d_saved_views_user_id", table_name="g3d_saved_views")
    op.drop_table("g3d_saved_views")

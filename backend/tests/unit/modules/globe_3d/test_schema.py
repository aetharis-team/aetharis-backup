"""Tests for Globe 3D database schema -- tables, columns, constraints, indexes."""

from __future__ import annotations

from backend.core.database import Base
from backend.modules.globe_3d.models import SavedView, TrackedObject  # noqa: F401


class TestSavedViewsTable:
    """Verify g3d_saved_views table structure."""

    def test_table_exists_in_metadata(self):
        tables = Base.metadata.tables
        assert "g3d_saved_views" in tables

    def test_columns(self):
        table = Base.metadata.tables["g3d_saved_views"]
        col_names = {c.name for c in table.columns}
        expected = {
            "id",
            "user_id",
            "name",
            "description",
            "camera_position",
            "camera_orientation",
            "tracked_object_ids",
            "filters",
            "is_default",
            "created_at",
            "updated_at",
        }
        assert expected == col_names

    def test_fk_user_id_cascade(self):
        table = Base.metadata.tables["g3d_saved_views"]
        fks = list(table.foreign_keys)
        assert len(fks) == 1
        fk = fks[0]
        assert fk.column.table.name == "users"
        assert fk.column.name == "id"
        assert fk.parent.name == "user_id"
        assert fk.ondelete == "CASCADE"

    def test_unique_constraint_user_name(self):
        table = Base.metadata.tables["g3d_saved_views"]
        unique_constraints = [
            c for c in table.constraints if hasattr(c, "columns") and len(c.columns) > 1
        ]
        col_sets = [frozenset(c.name for c in uc.columns) for uc in unique_constraints]
        assert frozenset({"user_id", "name"}) in col_sets

    def test_is_default_not_nullable(self):
        table = Base.metadata.tables["g3d_saved_views"]
        col = table.columns["is_default"]
        assert col.nullable is False

    def test_json_columns_nullable(self):
        table = Base.metadata.tables["g3d_saved_views"]
        for col_name in ("camera_orientation", "tracked_object_ids", "filters"):
            assert table.columns[col_name].nullable is True, f"{col_name} should be nullable"

    def test_camera_position_not_nullable(self):
        table = Base.metadata.tables["g3d_saved_views"]
        assert table.columns["camera_position"].nullable is False


class TestTrackedObjectsTable:
    """Verify g3d_tracked_objects table structure."""

    def test_table_exists_in_metadata(self):
        tables = Base.metadata.tables
        assert "g3d_tracked_objects" in tables

    def test_columns(self):
        table = Base.metadata.tables["g3d_tracked_objects"]
        col_names = {c.name for c in table.columns}
        expected = {
            "id",
            "user_id",
            "norad_id",
            "custom_label",
            "custom_color",
            "notes",
            "is_favorite",
            "created_at",
        }
        assert expected == col_names

    def test_fk_user_id_cascade(self):
        table = Base.metadata.tables["g3d_tracked_objects"]
        fks = list(table.foreign_keys)
        assert len(fks) == 1
        fk = fks[0]
        assert fk.column.table.name == "users"
        assert fk.ondelete == "CASCADE"

    def test_unique_constraint_user_norad(self):
        table = Base.metadata.tables["g3d_tracked_objects"]
        unique_constraints = [
            c for c in table.constraints if hasattr(c, "columns") and len(c.columns) > 1
        ]
        col_sets = [frozenset(c.name for c in uc.columns) for uc in unique_constraints]
        assert frozenset({"user_id", "norad_id"}) in col_sets

    def test_is_favorite_not_nullable(self):
        table = Base.metadata.tables["g3d_tracked_objects"]
        col = table.columns["is_favorite"]
        assert col.nullable is False

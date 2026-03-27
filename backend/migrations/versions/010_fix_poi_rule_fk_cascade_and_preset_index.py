"""Fix de_pois.rule_id FK ondelete CASCADE and add preset partial unique index.

Revision ID: 010
Revises: 009
Create Date: 2026-03-09

Changes:
- de_pois.rule_id: drop FK constraint and recreate with ondelete=CASCADE
- de_discovery_rules: add partial unique index on (name) WHERE user_id IS NULL
  (PostgreSQL-only; skipped on SQLite)

Closes #18 (ISSUE-18-A, ISSUE-18-C)
"""

from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ISSUE-18-A: ALTER de_pois.rule_id FK to ondelete=CASCADE
    # PostgreSQL requires dropping and recreating the FK constraint
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        # Drop existing FK constraint (name from original migration)
        op.drop_constraint("de_pois_rule_id_fkey", "de_pois", type_="foreignkey")
        op.create_foreign_key(
            "de_pois_rule_id_fkey",
            "de_pois",
            "de_discovery_rules",
            ["rule_id"],
            ["id"],
            ondelete="CASCADE",
        )

        # ISSUE-18-C: partial unique index for preset names (user_id IS NULL)
        # Raw SQL required: Alembic op.create_index() does not support WHERE clauses
        # (partial indexes are a PostgreSQL-specific feature)
        op.execute(
            "CREATE UNIQUE INDEX uq_de_rule_preset_name "
            "ON de_discovery_rules (name) WHERE user_id IS NULL"
        )


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        op.drop_index("uq_de_rule_preset_name", table_name="de_discovery_rules")

        op.drop_constraint("de_pois_rule_id_fkey", "de_pois", type_="foreignkey")
        op.create_foreign_key(
            "de_pois_rule_id_fkey",
            "de_pois",
            "de_discovery_rules",
            ["rule_id"],
            ["id"],
        )

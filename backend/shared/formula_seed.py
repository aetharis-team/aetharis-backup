"""Seed data for the 27 shared formulas (aggregator).

Imports per-module formula definitions and provides seed_formulas()
for DB insertion at startup.

NOTE(F-412): Formula definitions are Python dicts (not JSON/YAML)
to preserve type checking and IDE navigation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from backend.shared.formula_repository import FormulaRepository
from backend.shared.formula_seed_cosmic_queries import COSMIC_QUERIES_FORMULAS
from backend.shared.formula_seed_discovery_engine import DISCOVERY_ENGINE_FORMULAS
from backend.shared.formula_seed_launch_risk import LAUNCH_RISK_FORMULAS

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

SEED_FORMULAS: list[dict[str, Any]] = [
    *COSMIC_QUERIES_FORMULAS,
    *LAUNCH_RISK_FORMULAS,
    *DISCOVERY_ENGINE_FORMULAS,
]


async def seed_formulas(db: AsyncSession) -> int:
    """Insert seed formulas into DB (idempotent)."""
    repo = FormulaRepository(db)
    count = await repo.upsert_seed(SEED_FORMULAS)
    await db.commit()
    return count

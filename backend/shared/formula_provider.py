"""FormulaProvider: coefficient loader for services.

Four-layer fallback:
1. User overrides (per-user parameter customisation)
2. DB global (shared_formulas table)
3. SEED_FORMULAS (fallback if DB empty/unavailable)
4. Defaults in service signatures (if everything fails)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class FormulaProvider:
    """Loads formula coefficients from DB with seed fallback."""

    def __init__(self, db: AsyncSession | None = None) -> None:
        self._db = db
        self._cache: dict[str, dict[str, Any]] = {}
        self._loaded = False

    async def load(self, module: str) -> None:
        """Load all formulas for a module from DB, falling back to seed data."""
        if self._db is not None:
            try:
                from backend.shared.formula_repository import FormulaRepository

                repo = FormulaRepository(self._db)
                formulas = await repo.list_by_module(module)
                if formulas:
                    for f in formulas:
                        self._cache[f.key] = f.parameters
                    self._loaded = True
                    return
            except Exception:
                logger.warning(
                    "Failed to load formulas from DB, falling back to seed", exc_info=True
                )

        # Fallback to seed data
        from backend.shared.formula_seed import SEED_FORMULAS

        for entry in SEED_FORMULAS:
            if entry["module"] == module:
                params = entry.get("parameters", {})
                # Extract defaults from ParameterSpec-style dicts
                self._cache[entry["key"]] = {
                    k: v["default"] if isinstance(v, dict) and "default" in v else v
                    for k, v in params.items()
                }
        self._loaded = True

    def get_coefficients(self, key: str) -> dict[str, Any]:
        """Get all coefficients for a formula key."""
        return dict(self._cache.get(key, {}))

    def get_coefficient(self, key: str, param: str, default: Any = None) -> Any:
        """Get a single coefficient value."""
        coeffs = self._cache.get(key, {})
        val = coeffs.get(param, default)
        # Handle DB format (raw value) and seed format (dict with 'default')
        if isinstance(val, dict) and "default" in val:
            return val["default"]
        return val

    async def get_coefficient_for_user(
        self, user_id: uuid.UUID, key: str, param: str, default: Any = None
    ) -> Any:
        """Get a coefficient with 4-level fallback: user override -> DB -> seed -> default."""
        # 1. Check user override
        if self._db is not None:
            try:
                from backend.shared.formula_repository import FormulaRepository

                repo = FormulaRepository(self._db)
                override = await repo.get_user_override(user_id, key)
                if override is not None and param in override.parameters:
                    return override.parameters[param]
            except Exception:
                logger.warning(
                    "Failed to load user override for %s/%s", user_id, key, exc_info=True
                )

        # 2-3-4. Fall through to existing get_coefficient (DB/seed/default)
        return self.get_coefficient(key, param, default)

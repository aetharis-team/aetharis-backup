"""FormulaService -- business logic for shared formulas."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from backend.core.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from backend.core.models import UserRole
from backend.shared.formula_engine import FormulaEngine, FormulaEvaluationError
from backend.shared.formula_repository import FormulaRepository

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.shared.formula_models import Formula, UserFormulaOverride

logger = logging.getLogger(__name__)


class FormulaService:
    """Orchestrates formula CRUD, versioning, preview, and user overrides."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = FormulaRepository(db)

    # -- Private helpers ------------------------------------------------------

    async def _get_formula_or_raise(self, key: str) -> Formula:
        """Fetch a formula by key or raise NotFoundError."""
        formula = await self._repo.get_by_key(key)
        if formula is None:
            raise NotFoundError("Formula not found")
        return formula

    # -- Formulas (read) ------------------------------------------------------

    async def list_formulas(
        self,
        module: str | None,
        category: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Formula], int]:
        return await self._repo.list_all(
            module=module, category=category, offset=offset, limit=limit
        )

    async def get_formula(self, key: str) -> Formula:
        return await self._get_formula_or_raise(key)

    # -- Versions -------------------------------------------------------------

    async def list_versions(self, formula_key: str) -> tuple[Formula, list[Any]]:
        formula = await self._get_formula_or_raise(formula_key)
        versions = await self._repo.get_versions(formula.id)
        return formula, versions

    # -- Preview --------------------------------------------------------------

    async def preview_formula(
        self,
        formula_key: str,
        variables: dict[str, float | int],
        expression_override: str | None,
        user_role: str,
    ) -> tuple[Any, str, dict[str, Any]]:
        """Evaluate a formula and return (result, expression, variables)."""
        formula = await self._get_formula_or_raise(formula_key)

        if expression_override and user_role != UserRole.ADMIN:
            raise ForbiddenError("expression_override requires admin role")

        expression = expression_override or formula.expression
        engine = FormulaEngine()

        defaults = {
            k: v["default"] for k, v in (formula.parameters or {}).items() if "default" in v
        }
        resolved = {**defaults, **variables}

        try:
            result = engine.evaluate(expression, resolved)
        except FormulaEvaluationError as exc:
            logger.warning("formula_preview_error key=%s err=%s", formula_key, exc)
            raise DomainValidationError("Formula evaluation failed") from exc

        return result, expression, resolved

    # -- Revert ---------------------------------------------------------------

    async def revert_formula(
        self, formula_key: str, target_version: int, user_id: uuid.UUID
    ) -> Formula:
        formula = await self._get_formula_or_raise(formula_key)

        try:
            await self._repo.revert_to_version(formula, target_version, changed_by=user_id)
        except ValueError as exc:
            raise NotFoundError("Target version not found") from exc

        await self._db.commit()
        await self._db.refresh(formula)
        return formula

    # -- Update ---------------------------------------------------------------

    async def update_formula(
        self,
        formula_key: str,
        body: Any,
        user_id: uuid.UUID,
    ) -> Formula:
        formula = await self._get_formula_or_raise(formula_key)

        if body.expression is not None:
            engine = FormulaEngine()
            errors = engine.validate_expression(body.expression)
            if errors:
                raise DomainValidationError(f"Invalid expression: {'; '.join(errors)}")

        update_kwargs: dict[str, Any] = {}
        for field_name in (
            "expression",
            "parameters",
            "latex",
            "name",
            "description",
            "category",
            "validity_range_min",
            "validity_range_max",
            "source",
        ):
            val = getattr(body, field_name)
            if val is not None:
                update_kwargs[field_name] = val

        update_kwargs["change_summary"] = body.change_summary
        update_kwargs["changed_by"] = user_id

        await self._repo.update_formula(formula, **update_kwargs)
        await self._db.commit()
        await self._db.refresh(formula)
        return formula

    # -- User overrides -------------------------------------------------------

    async def list_user_overrides(self, user_id: uuid.UUID) -> list[UserFormulaOverride]:
        return await self._repo.get_user_overrides(user_id)

    async def get_user_override(self, user_id: uuid.UUID, formula_key: str) -> UserFormulaOverride:
        await self._get_formula_or_raise(formula_key)
        override = await self._repo.get_user_override(user_id, formula_key)
        if override is None:
            raise NotFoundError("No override found")
        return override

    async def upsert_user_override(
        self, user_id: uuid.UUID, formula_key: str, parameters: dict[str, Any]
    ) -> UserFormulaOverride:
        await self._get_formula_or_raise(formula_key)
        override = await self._repo.upsert_user_override(user_id, formula_key, parameters)
        await self._db.commit()
        await self._db.refresh(override)
        return override

    async def delete_user_override(self, user_id: uuid.UUID, formula_key: str) -> None:
        await self._get_formula_or_raise(formula_key)
        deleted = await self._repo.delete_user_override(user_id, formula_key)
        if deleted:
            await self._db.commit()

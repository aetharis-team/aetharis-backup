"""Repository for Formula CRUD, versioning, and seed operations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select

from backend.shared.formula_models import Formula, FormulaVersion, UserFormulaOverride

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

# Sentinel for distinguishing "not provided" from None
_SENTINEL = object()


class FormulaRepository:
    """Data-access layer for shared formulas."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # -- Read -----------------------------------------------------------------

    async def get_by_key(self, key: str) -> Formula | None:
        result = await self._db.execute(select(Formula).where(Formula.key == key))
        return result.scalar_one_or_none()

    async def get_by_id(self, formula_id: uuid.UUID) -> Formula | None:
        result = await self._db.execute(select(Formula).where(Formula.id == formula_id))
        return result.scalar_one_or_none()

    async def list_all(
        self,
        *,
        module: str | None = None,
        category: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Formula], int]:
        stmt = select(Formula)
        count_stmt = select(func.count()).select_from(Formula)

        if module:
            stmt = stmt.where(Formula.module == module)
            count_stmt = count_stmt.where(Formula.module == module)
        if category:
            stmt = stmt.where(Formula.category == category)
            count_stmt = count_stmt.where(Formula.category == category)

        count_result = await self._db.execute(count_stmt)
        total = count_result.scalar() or 0

        stmt = stmt.order_by(Formula.key).offset(offset).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all()), total

    async def list_by_module(self, module: str, *, limit: int = 200) -> list[Formula]:
        result = await self._db.execute(
            select(Formula).where(Formula.module == module).order_by(Formula.key).limit(limit)
        )
        return list(result.scalars().all())

    # -- Write ----------------------------------------------------------------

    async def create_formula(
        self,
        *,
        key: str,
        name: str,
        description: str = "",
        expression: str,
        parameters: dict[str, Any] | None = None,
        latex: str = "",
        category: str = "",
        validity_range_min: float | None = None,
        validity_range_max: float | None = None,
        source: str = "",
        is_system: bool = False,
    ) -> Formula:
        # caller is responsible for commit
        module = key.split(".")[0] if "." in key else key
        formula = Formula(
            key=key,
            name=name,
            description=description,
            expression=expression,
            parameters=parameters or {},
            latex=latex,
            category=category,
            validity_range_min=validity_range_min,
            validity_range_max=validity_range_max,
            source=source,
            module=module,
            is_system=is_system,
        )
        self._db.add(formula)
        await self._db.flush()
        return formula

    async def update_formula(
        self,
        formula: Formula,
        *,
        expression: str | None = None,
        parameters: dict[str, Any] | None = None,
        latex: str | None = None,
        name: str | None = None,
        description: str | None = None,
        category: str | None = None,
        validity_range_min: float | None = _SENTINEL,  # type: ignore[assignment]  # sentinel pattern uses object() as default marker, incompatible with float|None annotation
        validity_range_max: float | None = _SENTINEL,  # type: ignore[assignment]  # sentinel pattern uses object() as default marker, incompatible with float|None annotation
        source: str | None = None,
        change_summary: str = "",
        changed_by: uuid.UUID | None = None,
    ) -> Formula:
        # 1. Snapshot current state into versions table
        snapshot = FormulaVersion(
            formula_id=formula.id,
            version=formula.version,
            expression=formula.expression,
            parameters=formula.parameters,
            latex=formula.latex,
            change_summary=change_summary,
            changed_by=changed_by,
        )
        self._db.add(snapshot)

        # 2. Apply changes
        if expression is not None:
            formula.expression = expression
        if parameters is not None:
            formula.parameters = parameters
        if latex is not None:
            formula.latex = latex
        if name is not None:
            formula.name = name
        if description is not None:
            formula.description = description
        if category is not None:
            formula.category = category
        if validity_range_min is not _SENTINEL:
            formula.validity_range_min = validity_range_min
        if validity_range_max is not _SENTINEL:
            formula.validity_range_max = validity_range_max
        if source is not None:
            formula.source = source

        formula.version += 1
        formula.updated_at = datetime.now(UTC)
        await self._db.flush()
        return formula

    async def delete_formula(self, formula: Formula) -> None:
        if formula.is_system:
            raise ValueError("Cannot delete a system formula")
        await self._db.delete(formula)
        await self._db.flush()

    # -- Versioning -----------------------------------------------------------

    async def get_versions(self, formula_id: uuid.UUID, *, limit: int = 20) -> list[FormulaVersion]:
        result = await self._db.execute(
            select(FormulaVersion)
            .where(FormulaVersion.formula_id == formula_id)
            .order_by(FormulaVersion.version.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_version(self, formula_id: uuid.UUID, version: int) -> FormulaVersion | None:
        result = await self._db.execute(
            select(FormulaVersion).where(
                FormulaVersion.formula_id == formula_id,
                FormulaVersion.version == version,
            )
        )
        return result.scalar_one_or_none()

    async def revert_to_version(
        self,
        formula: Formula,
        target_version: int,
        *,
        changed_by: uuid.UUID | None = None,
    ) -> Formula:
        target = await self.get_version(formula.id, target_version)
        if target is None:
            raise ValueError(f"Version {target_version} not found")

        # Snapshot current state (revert is versioned too)
        snapshot = FormulaVersion(
            formula_id=formula.id,
            version=formula.version,
            expression=formula.expression,
            parameters=formula.parameters,
            latex=formula.latex,
            change_summary=f"Before revert to v{target_version}",
            changed_by=changed_by,
        )
        self._db.add(snapshot)

        # Apply target values, version++ (NEVER reset)
        formula.expression = target.expression
        formula.parameters = target.parameters
        formula.latex = target.latex
        formula.version += 1
        formula.updated_at = datetime.now(UTC)
        await self._db.flush()
        return formula

    # -- Seed (bulk) ----------------------------------------------------------

    async def upsert_seed(self, formulas: list[dict[str, Any]]) -> int:
        """Insert seed formulas, skip existing keys. Returns count of inserted."""
        inserted = 0
        for entry in formulas:
            key = entry["key"]
            existing = await self.get_by_key(key)
            if existing is not None:
                continue

            module = key.split(".")[0] if "." in key else key
            formula = Formula(
                key=key,
                name=entry["name"],
                description=entry.get("description", ""),
                expression=entry["expression"],
                parameters=entry.get("parameters", {}),
                latex=entry.get("latex", ""),
                category=entry.get("category", ""),
                validity_range_min=entry.get("validity_range_min"),
                validity_range_max=entry.get("validity_range_max"),
                source=entry.get("source", ""),
                module=module,
                is_system=entry.get("is_system", True),
            )
            self._db.add(formula)
            inserted += 1

        if inserted:
            await self._db.flush()
        return inserted

    # -- User overrides -------------------------------------------------------

    async def get_user_overrides(
        self, user_id: uuid.UUID, *, limit: int = 200
    ) -> list[UserFormulaOverride]:
        result = await self._db.execute(
            select(UserFormulaOverride)
            .where(UserFormulaOverride.user_id == user_id)
            .order_by(UserFormulaOverride.formula_key)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_user_override(
        self, user_id: uuid.UUID, formula_key: str
    ) -> UserFormulaOverride | None:
        result = await self._db.execute(
            select(UserFormulaOverride).where(
                UserFormulaOverride.user_id == user_id,
                UserFormulaOverride.formula_key == formula_key,
            )
        )
        return result.scalar_one_or_none()

    async def upsert_user_override(
        self, user_id: uuid.UUID, formula_key: str, parameters: dict[str, Any]
    ) -> UserFormulaOverride:
        existing = await self.get_user_override(user_id, formula_key)
        if existing is not None:
            existing.parameters = parameters
            existing.updated_at = datetime.now(UTC)
            await self._db.flush()
            return existing

        override = UserFormulaOverride(
            user_id=user_id,
            formula_key=formula_key,
            parameters=parameters,
        )
        self._db.add(override)
        await self._db.flush()
        return override

    async def delete_user_override(self, user_id: uuid.UUID, formula_key: str) -> bool:
        existing = await self.get_user_override(user_id, formula_key)
        if existing is None:
            return False
        await self._db.delete(existing)
        await self._db.flush()
        return True

"""Tests for Formula and FormulaVersion ORM models."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.shared.formula_models import Formula, FormulaVersion

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

pytestmark = pytest.mark.anyio


# ---------------------------------------------------------------------------
# TestFormulaModel
# ---------------------------------------------------------------------------


class TestFormulaModel:
    """Formula ORM model basics."""

    async def test_create_formula(self, test_session: AsyncSession) -> None:
        f = Formula(
            key="test.basic",
            name="Basic Formula",
            expression="x + 1",
            module="test",
        )
        test_session.add(f)
        await test_session.flush()

        assert f.id is not None
        assert f.key == "test.basic"
        assert f.version == 1
        assert f.is_system is True

    async def test_defaults(self, test_session: AsyncSession) -> None:
        f = Formula(
            key="test.defaults",
            name="Defaults",
            expression="1",
            module="test",
        )
        test_session.add(f)
        await test_session.flush()

        assert f.description == ""
        assert f.parameters == {}
        assert f.latex == ""
        assert f.category == ""
        assert f.validity_range_min is None
        assert f.validity_range_max is None
        assert f.source == ""
        assert f.updated_at is None
        assert f.created_at is not None

    async def test_key_uniqueness(self, test_session: AsyncSession) -> None:
        f1 = Formula(key="test.unique", name="F1", expression="1", module="test")
        f2 = Formula(key="test.unique", name="F2", expression="2", module="test")
        test_session.add(f1)
        await test_session.flush()
        test_session.add(f2)
        with pytest.raises(IntegrityError):
            await test_session.flush()

    async def test_all_fields(self, test_session: AsyncSession) -> None:
        f = Formula(
            key="launch_risk.debris",
            name="Debris density",
            description="Scales density to score",
            expression="min(d * k, m)",
            parameters={"k": {"default": 2500}, "m": {"default": 25}},
            latex=r"\min(d \cdot k, m)",
            category="risk_model",
            validity_range_min=0.0,
            validity_range_max=100.0,
            source="NASA",
            module="launch_risk",
            is_system=True,
            version=1,
        )
        test_session.add(f)
        await test_session.flush()

        result = await test_session.execute(
            select(Formula).where(Formula.key == "launch_risk.debris")
        )
        loaded = result.scalar_one()
        assert loaded.name == "Debris density"
        assert loaded.parameters["k"]["default"] == 2500
        assert loaded.validity_range_min == 0.0
        assert loaded.module == "launch_risk"


# ---------------------------------------------------------------------------
# TestFormulaVersionModel
# ---------------------------------------------------------------------------


class TestFormulaVersionModel:
    """FormulaVersion ORM model basics."""

    async def test_create_version(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.ver", name="V", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v = FormulaVersion(
            formula_id=f.id,
            version=1,
            expression="1",
            parameters={},
        )
        test_session.add(v)
        await test_session.flush()

        assert v.id is not None
        assert v.formula_id == f.id
        assert v.version == 1

    async def test_unique_formula_version(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.uq", name="UQ", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v1 = FormulaVersion(formula_id=f.id, version=1, expression="1")
        v2 = FormulaVersion(formula_id=f.id, version=1, expression="2")
        test_session.add(v1)
        await test_session.flush()
        test_session.add(v2)
        with pytest.raises(IntegrityError):
            await test_session.flush()

    async def test_cascade_delete(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.cascade", name="Cascade", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v = FormulaVersion(formula_id=f.id, version=1, expression="1")
        test_session.add(v)
        await test_session.flush()

        fid = f.id
        await test_session.delete(f)
        await test_session.flush()

        result = await test_session.execute(
            select(FormulaVersion).where(FormulaVersion.formula_id == fid)
        )
        assert result.scalar_one_or_none() is None

    async def test_version_defaults(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.vdef", name="VD", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v = FormulaVersion(formula_id=f.id, version=1, expression="x")
        test_session.add(v)
        await test_session.flush()

        assert v.parameters == {}
        assert v.latex == ""
        assert v.change_summary == ""
        assert v.changed_by is None
        assert v.created_at is not None


# ---------------------------------------------------------------------------
# TestFormulaRelationship
# ---------------------------------------------------------------------------


class TestFormulaRelationship:
    """Formula <-> FormulaVersion relationship."""

    async def test_versions_loaded(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.rel", name="Rel", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v1 = FormulaVersion(formula_id=f.id, version=1, expression="1")
        v2 = FormulaVersion(formula_id=f.id, version=2, expression="x+1")
        test_session.add_all([v1, v2])
        await test_session.flush()

        # Re-query to ensure relationship loads
        result = await test_session.execute(select(Formula).where(Formula.key == "test.rel"))
        loaded = result.scalar_one()
        # Access versions (lazy load in async needs selectinload or explicit await)
        versions = await test_session.run_sync(lambda _: loaded.versions)
        assert len(versions) == 2

    async def test_versions_ordering(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.order", name="Order", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        for i in range(1, 4):
            test_session.add(FormulaVersion(formula_id=f.id, version=i, expression=str(i)))
        await test_session.flush()

        result = await test_session.execute(select(Formula).where(Formula.key == "test.order"))
        loaded = result.scalar_one()
        versions = await test_session.run_sync(lambda _: loaded.versions)
        # Should be desc order (3, 2, 1)
        assert [v.version for v in versions] == [3, 2, 1]

    async def test_version_back_populates(self, test_session: AsyncSession) -> None:
        f = Formula(key="test.bp", name="BP", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v = FormulaVersion(formula_id=f.id, version=1, expression="1")
        test_session.add(v)
        await test_session.flush()

        result = await test_session.execute(
            select(FormulaVersion).where(FormulaVersion.formula_id == f.id)
        )
        loaded_v = result.scalar_one()
        formula = await test_session.run_sync(lambda _: loaded_v.formula)
        assert formula.key == "test.bp"

    async def test_regression_issue21_versions_selectin(self, test_session: AsyncSession) -> None:
        """Formula.versions must be pre-loaded (lazy=selectin) -- no MissingGreenlet in async context."""
        f = Formula(key="test.selectin", name="Selectin", expression="1", module="test")
        test_session.add(f)
        await test_session.flush()

        v1 = FormulaVersion(formula_id=f.id, version=1, expression="1")
        v2 = FormulaVersion(formula_id=f.id, version=2, expression="2")
        test_session.add_all([v1, v2])
        await test_session.flush()
        test_session.expire_all()

        result = await test_session.execute(select(Formula).where(Formula.key == "test.selectin"))
        loaded = result.scalar_one()
        # With lazy="selectin", versions are loaded eagerly -- direct access must not raise MissingGreenlet
        assert len(loaded.versions) == 2
        assert loaded.versions[0].version == 2  # desc order


# ---------------------------------------------------------------------------
# TestUserFormulaOverrideModel
# ---------------------------------------------------------------------------


class TestUserFormulaOverrideModel:
    """UserFormulaOverride ORM model basics."""

    async def test_create_override(self, test_session: AsyncSession) -> None:
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_models import UserFormulaOverride

        user = User(email="over@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        test_session.add(user)
        await test_session.flush()

        override = UserFormulaOverride(
            user_id=user.id,
            formula_key="test.basic",
            parameters={"k": 5000},
        )
        test_session.add(override)
        await test_session.flush()

        assert override.id is not None
        assert override.user_id == user.id
        assert override.formula_key == "test.basic"
        assert override.parameters == {"k": 5000}
        assert override.created_at is not None
        assert override.updated_at is not None

    async def test_unique_user_key(self, test_session: AsyncSession) -> None:
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_models import UserFormulaOverride

        user = User(email="uq@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        test_session.add(user)
        await test_session.flush()

        o1 = UserFormulaOverride(user_id=user.id, formula_key="test.k", parameters={"a": 1})
        o2 = UserFormulaOverride(user_id=user.id, formula_key="test.k", parameters={"a": 2})
        test_session.add(o1)
        await test_session.flush()
        test_session.add(o2)
        with pytest.raises(IntegrityError):
            await test_session.flush()

    async def test_different_users_same_key(self, test_session: AsyncSession) -> None:
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_models import UserFormulaOverride

        u1 = User(email="u1@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        u2 = User(email="u2@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        test_session.add_all([u1, u2])
        await test_session.flush()

        o1 = UserFormulaOverride(user_id=u1.id, formula_key="test.shared", parameters={"a": 1})
        o2 = UserFormulaOverride(user_id=u2.id, formula_key="test.shared", parameters={"a": 2})
        test_session.add_all([o1, o2])
        await test_session.flush()

        assert o1.id != o2.id

    async def test_user_fk_exists(self, test_session: AsyncSession) -> None:
        """FK to users exists (ON DELETE CASCADE enforced by PostgreSQL, not SQLite)."""
        from backend.shared.formula_models import UserFormulaOverride

        table = UserFormulaOverride.__table__
        fks = list(table.foreign_keys)
        user_fk = next(fk for fk in fks if fk.column.table.name == "users")
        assert user_fk.ondelete == "CASCADE"

    async def test_defaults(self, test_session: AsyncSession) -> None:
        from backend.core.models import User, UserRole
        from backend.core.security import hash_password
        from backend.shared.formula_models import UserFormulaOverride

        user = User(email="def@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
        test_session.add(user)
        await test_session.flush()

        override = UserFormulaOverride(user_id=user.id, formula_key="test.def", parameters={})
        test_session.add(override)
        await test_session.flush()

        assert override.parameters == {}

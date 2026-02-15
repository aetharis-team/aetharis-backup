"""Tests for FormulaRepository (CRUD, versioning, seed)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

from backend.shared.formula_models import Formula
from backend.shared.formula_repository import FormulaRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User

pytestmark = pytest.mark.anyio


@pytest.fixture
def repo(test_session: AsyncSession) -> FormulaRepository:
    return FormulaRepository(test_session)


@pytest.fixture
async def sample_formula(repo: FormulaRepository) -> Formula:
    return await repo.create_formula(
        key="test.sample",
        name="Sample Formula",
        expression="x + 1",
        parameters={"x": {"default": 1}},
        latex="x + 1",
        category="testing",
    )


# ---------------------------------------------------------------------------
# TestRead
# ---------------------------------------------------------------------------


class TestRead:
    """Read operations."""

    async def test_get_by_key(self, repo: FormulaRepository, sample_formula: Formula) -> None:
        found = await repo.get_by_key("test.sample")
        assert found is not None
        assert found.id == sample_formula.id

    async def test_get_by_key_not_found(self, repo: FormulaRepository) -> None:
        found = await repo.get_by_key("nonexistent")
        assert found is None

    async def test_get_by_id(self, repo: FormulaRepository, sample_formula: Formula) -> None:
        found = await repo.get_by_id(sample_formula.id)
        assert found is not None
        assert found.key == "test.sample"

    async def test_get_by_id_not_found(self, repo: FormulaRepository) -> None:
        found = await repo.get_by_id(uuid.uuid4())
        assert found is None

    async def test_list_all(self, repo: FormulaRepository) -> None:
        await repo.create_formula(key="a.one", name="A1", expression="1")
        await repo.create_formula(key="b.two", name="B2", expression="2")
        formulas, total = await repo.list_all()
        assert total == 2
        assert len(formulas) == 2

    async def test_list_all_filter_module(self, repo: FormulaRepository) -> None:
        await repo.create_formula(key="mod_a.one", name="A1", expression="1")
        await repo.create_formula(key="mod_b.two", name="B2", expression="2")
        formulas, total = await repo.list_all(module="mod_a")
        assert total == 1
        assert formulas[0].key == "mod_a.one"

    async def test_list_all_filter_category(self, repo: FormulaRepository) -> None:
        await repo.create_formula(key="x.a", name="A", expression="1", category="cat_x")
        await repo.create_formula(key="x.b", name="B", expression="2", category="cat_y")
        formulas, total = await repo.list_all(category="cat_x")
        assert total == 1
        assert formulas[0].key == "x.a"

    async def test_list_all_pagination(self, repo: FormulaRepository) -> None:
        for i in range(5):
            await repo.create_formula(key=f"page.f{i}", name=f"F{i}", expression=str(i))
        formulas, total = await repo.list_all(offset=2, limit=2)
        assert total == 5
        assert len(formulas) == 2

    async def test_list_by_module(self, repo: FormulaRepository) -> None:
        await repo.create_formula(key="lr.one", name="LR1", expression="1")
        await repo.create_formula(key="lr.two", name="LR2", expression="2")
        await repo.create_formula(key="cq.one", name="CQ1", expression="3")
        formulas = await repo.list_by_module("lr")
        assert len(formulas) == 2
        assert all(f.module == "lr" for f in formulas)


# ---------------------------------------------------------------------------
# TestCreate
# ---------------------------------------------------------------------------


class TestCreate:
    """Create operations."""

    async def test_create(self, repo: FormulaRepository) -> None:
        f = await repo.create_formula(
            key="new.formula",
            name="New Formula",
            expression="a + b",
            parameters={"a": {"default": 1}},
        )
        assert f.id is not None
        assert f.key == "new.formula"
        assert f.module == "new"
        assert f.version == 1
        assert f.is_system is False

    async def test_module_extraction(self, repo: FormulaRepository) -> None:
        f = await repo.create_formula(
            key="launch_risk.debris", name="D", expression="1"
        )
        assert f.module == "launch_risk"

    async def test_module_extraction_no_dot(self, repo: FormulaRepository) -> None:
        f = await repo.create_formula(key="standalone", name="S", expression="1")
        assert f.module == "standalone"

    async def test_duplicate_key(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        with pytest.raises(IntegrityError):
            await repo.create_formula(
                key="test.sample", name="Dup", expression="dup"
            )


# ---------------------------------------------------------------------------
# TestUpdate
# ---------------------------------------------------------------------------


class TestUpdate:
    """Update operations with version snapshotting."""

    async def test_update_creates_snapshot(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        await repo.update_formula(
            sample_formula,
            expression="x + 2",
            change_summary="Changed constant",
        )
        versions = await repo.get_versions(sample_formula.id)
        assert len(versions) == 1
        assert versions[0].version == 1
        assert versions[0].expression == "x + 1"  # old value

    async def test_update_increments_version(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        assert sample_formula.version == 1
        await repo.update_formula(sample_formula, expression="x + 2")
        assert sample_formula.version == 2

    async def test_update_sets_updated_at(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        assert sample_formula.updated_at is None
        await repo.update_formula(sample_formula, expression="x + 2")
        assert sample_formula.updated_at is not None

    async def test_partial_update(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        original_expr = sample_formula.expression
        await repo.update_formula(sample_formula, name="Updated Name")
        assert sample_formula.name == "Updated Name"
        assert sample_formula.expression == original_expr

    async def test_update_parameters(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        new_params = {"x": {"default": 10}, "y": {"default": 5}}
        await repo.update_formula(sample_formula, parameters=new_params)
        assert sample_formula.parameters == new_params


# ---------------------------------------------------------------------------
# TestDelete
# ---------------------------------------------------------------------------


class TestDelete:
    """Delete operations."""

    async def test_delete_non_system(self, repo: FormulaRepository) -> None:
        f = await repo.create_formula(
            key="del.me", name="Del", expression="1", is_system=False
        )
        fid = f.id
        await repo.delete_formula(f)
        assert await repo.get_by_id(fid) is None

    async def test_delete_system_raises(
        self, repo: FormulaRepository, test_session: AsyncSession
    ) -> None:
        f = Formula(
            key="sys.protected",
            name="System",
            expression="1",
            module="sys",
            is_system=True,
        )
        test_session.add(f)
        await test_session.flush()

        with pytest.raises(ValueError, match="system formula"):
            await repo.delete_formula(f)


# ---------------------------------------------------------------------------
# TestVersioning
# ---------------------------------------------------------------------------


class TestVersioning:
    """Version history and revert."""

    async def test_get_versions_ordered(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        await repo.update_formula(sample_formula, expression="v2")
        await repo.update_formula(sample_formula, expression="v3")

        versions = await repo.get_versions(sample_formula.id)
        assert len(versions) == 2
        # desc order
        assert versions[0].version == 2
        assert versions[1].version == 1

    async def test_get_specific_version(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        await repo.update_formula(sample_formula, expression="v2")
        v = await repo.get_version(sample_formula.id, 1)
        assert v is not None
        assert v.expression == "x + 1"

    async def test_get_version_not_found(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        v = await repo.get_version(sample_formula.id, 999)
        assert v is None

    async def test_revert_restores_values(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        original_expr = sample_formula.expression
        await repo.update_formula(sample_formula, expression="v2", latex="L2")
        await repo.revert_to_version(sample_formula, target_version=1)

        assert sample_formula.expression == original_expr
        assert sample_formula.version == 3  # 1 -> 2 -> 3 (revert)

    async def test_revert_creates_snapshot(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        await repo.update_formula(sample_formula, expression="v2")
        await repo.revert_to_version(sample_formula, target_version=1)

        versions = await repo.get_versions(sample_formula.id)
        # v1 (initial update), v2 (before revert)
        assert len(versions) == 2

    async def test_revert_invalid_version(
        self, repo: FormulaRepository, sample_formula: Formula
    ) -> None:
        with pytest.raises(ValueError, match="not found"):
            await repo.revert_to_version(sample_formula, target_version=999)


# ---------------------------------------------------------------------------
# TestUpsert
# ---------------------------------------------------------------------------


class TestUpsert:
    """Seed/upsert operations."""

    async def test_insert_new(self, repo: FormulaRepository) -> None:
        seeds = [
            {"key": "seed.a", "name": "A", "expression": "1"},
            {"key": "seed.b", "name": "B", "expression": "2"},
        ]
        count = await repo.upsert_seed(seeds)
        assert count == 2

    async def test_skip_existing(self, repo: FormulaRepository, sample_formula: Formula) -> None:
        seeds = [
            {"key": "test.sample", "name": "Overwrite?", "expression": "99"},
            {"key": "seed.new", "name": "New", "expression": "1"},
        ]
        count = await repo.upsert_seed(seeds)
        assert count == 1  # only seed.new inserted

        # Original unchanged
        found = await repo.get_by_key("test.sample")
        assert found is not None
        assert found.expression == "x + 1"

    async def test_upsert_returns_count(self, repo: FormulaRepository) -> None:
        seeds = [{"key": "cnt.a", "name": "A", "expression": "1"}]
        c1 = await repo.upsert_seed(seeds)
        assert c1 == 1
        c2 = await repo.upsert_seed(seeds)
        assert c2 == 0  # idempotent

    async def test_upsert_sets_system_flag(self, repo: FormulaRepository) -> None:
        seeds = [{"key": "sys.flag", "name": "Sys", "expression": "1", "is_system": True}]
        await repo.upsert_seed(seeds)
        f = await repo.get_by_key("sys.flag")
        assert f is not None
        assert f.is_system is True


# ---------------------------------------------------------------------------
# Fixtures for user overrides
# ---------------------------------------------------------------------------


@pytest.fixture
async def test_user(test_session: AsyncSession) -> "User":
    from backend.core.models import User, UserRole
    from backend.core.security import hash_password

    user = User(email="formula_user@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
    test_session.add(user)
    await test_session.flush()
    return user


@pytest.fixture
async def test_user_2(test_session: AsyncSession) -> "User":
    from backend.core.models import User, UserRole
    from backend.core.security import hash_password

    user = User(email="formula_user2@test.com", hashed_password=hash_password("p"), role=UserRole.USER)
    test_session.add(user)
    await test_session.flush()
    return user


# ---------------------------------------------------------------------------
# TestUserOverrides
# ---------------------------------------------------------------------------


class TestUserOverrides:
    """User formula override CRUD."""

    async def test_upsert_creates_new(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        override = await repo.upsert_user_override(
            test_user.id, "test.formula", {"k": 5000}
        )
        assert override.user_id == test_user.id
        assert override.formula_key == "test.formula"
        assert override.parameters == {"k": 5000}

    async def test_upsert_updates_existing(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        await repo.upsert_user_override(test_user.id, "test.formula", {"k": 5000})
        updated = await repo.upsert_user_override(test_user.id, "test.formula", {"k": 9999})
        assert updated.parameters == {"k": 9999}

        # Only one row should exist
        overrides = await repo.get_user_overrides(test_user.id)
        assert len(overrides) == 1

    async def test_get_user_override(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        await repo.upsert_user_override(test_user.id, "test.formula", {"k": 5000})
        found = await repo.get_user_override(test_user.id, "test.formula")
        assert found is not None
        assert found.parameters == {"k": 5000}

    async def test_get_user_override_not_found(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        found = await repo.get_user_override(test_user.id, "nonexistent")
        assert found is None

    async def test_get_user_overrides_all(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        await repo.upsert_user_override(test_user.id, "test.a", {"x": 1})
        await repo.upsert_user_override(test_user.id, "test.b", {"y": 2})
        overrides = await repo.get_user_overrides(test_user.id)
        assert len(overrides) == 2
        keys = {o.formula_key for o in overrides}
        assert keys == {"test.a", "test.b"}

    async def test_get_user_overrides_empty(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        overrides = await repo.get_user_overrides(test_user.id)
        assert overrides == []

    async def test_delete_user_override(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        await repo.upsert_user_override(test_user.id, "test.formula", {"k": 5000})
        deleted = await repo.delete_user_override(test_user.id, "test.formula")
        assert deleted is True

        found = await repo.get_user_override(test_user.id, "test.formula")
        assert found is None

    async def test_delete_nonexistent_returns_false(
        self, repo: FormulaRepository, test_user: "User"
    ) -> None:
        deleted = await repo.delete_user_override(test_user.id, "nonexistent")
        assert deleted is False

    async def test_isolation_between_users(
        self, repo: FormulaRepository, test_user: "User", test_user_2: "User"
    ) -> None:
        await repo.upsert_user_override(test_user.id, "test.shared", {"k": 100})
        await repo.upsert_user_override(test_user_2.id, "test.shared", {"k": 200})

        o1 = await repo.get_user_override(test_user.id, "test.shared")
        o2 = await repo.get_user_override(test_user_2.id, "test.shared")
        assert o1 is not None and o1.parameters == {"k": 100}
        assert o2 is not None and o2.parameters == {"k": 200}

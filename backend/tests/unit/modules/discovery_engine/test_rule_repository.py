"""Tests for RuleRepository -- CRUD, stats, regression."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.discovery_engine.rule_repository import RuleRepository


@pytest.fixture
async def rule_repo(test_session: AsyncSession) -> RuleRepository:
    """RuleRepository bound to test session."""
    return RuleRepository(test_session)


# -- Rules DB CRUD ----------------------------------------------------------


class TestRulesDB:
    """Rules persistence in database."""

    async def test_save_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(
            user_id=user_id,
            name="custom_1",
            conditions=[{"field": "bp_rp", "operator": ">", "value": 4.5}],
            priority="high",
            tags=["test"],
        )
        assert rule.id is not None
        assert rule.name == "custom_1"

    async def test_get_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(
            user_id=user_id,
            name="r1",
            conditions=[],
            priority="medium",
        )
        fetched = await rule_repo.get_rule(rule.id)
        assert fetched is not None
        assert fetched.name == "r1"

    async def test_get_rule_not_found(self, rule_repo: RuleRepository) -> None:
        assert await rule_repo.get_rule(uuid.uuid4()) is None

    async def test_list_rules(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        await rule_repo.save_rule(user_id=user_id, name="r2", conditions=[])
        rules = await rule_repo.list_rules(user_id=user_id)
        assert len(rules) == 2

    async def test_list_rules_includes_global(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        await rule_repo.save_rule(user_id=None, name="global", conditions=[], is_preset=True)
        await rule_repo.save_rule(user_id=user_id, name="personal", conditions=[])
        rules = await rule_repo.list_rules(user_id=user_id)
        assert len(rules) == 2

    async def test_toggle_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        new_state = await rule_repo.toggle_rule(rule.id)
        assert new_state is False
        new_state = await rule_repo.toggle_rule(rule.id)
        assert new_state is True

    async def test_toggle_not_found(self, rule_repo: RuleRepository) -> None:
        assert await rule_repo.toggle_rule(uuid.uuid4()) is None

    async def test_delete_custom_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        assert await rule_repo.delete_rule(rule.id) is True
        assert await rule_repo.get_rule(rule.id) is None

    async def test_delete_preset_blocked(self, rule_repo: RuleRepository) -> None:
        rule = await rule_repo.save_rule(name="preset", conditions=[], is_preset=True)
        assert await rule_repo.delete_rule(rule.id) is False

    async def test_delete_not_found(self, rule_repo: RuleRepository) -> None:
        assert await rule_repo.delete_rule(uuid.uuid4()) is False


# -- Rule stats (F-328) -----------------------------------------------------


class TestRuleStats:
    """F-328: RuleRepository.get_rule_stats aggregates rule counts."""

    async def test_get_rule_stats_empty(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        stats = await rule_repo.get_rule_stats(user_id)
        assert stats["total"] == 0
        assert stats["enabled"] == 0
        assert stats["preset_count"] == 0
        assert stats["custom_count"] == 0

    async def test_get_rule_stats_with_data(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        """2 presets (1 enabled, 1 disabled) + 1 custom enabled."""
        await rule_repo.save_rule(name="preset_a", conditions=[], is_preset=True)
        preset_b = await rule_repo.save_rule(name="preset_b", conditions=[], is_preset=True)
        await rule_repo.toggle_rule(preset_b.id)  # disable
        await rule_repo.save_rule(user_id=user_id, name="custom_1", conditions=[])

        stats = await rule_repo.get_rule_stats(user_id)
        assert stats["total"] == 3
        assert stats["enabled"] == 2  # preset_a + custom_1
        assert stats["preset_count"] == 2
        assert stats["custom_count"] == 1


# -- Regression: ISSUE-24-D list_rules pagination ----------------------------


class TestRegressionISSUE24D:
    """ISSUE-24-D: list_rules accepts limit/offset params."""

    async def test_regression_ISSUE24D_list_rules_pagination(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        """list_rules must respect limit/offset parameters."""
        for i in range(5):
            await rule_repo.save_rule(user_id=user_id, name=f"rule_{i}", conditions=[])

        page1 = await rule_repo.list_rules(user_id=user_id, limit=2, offset=0)
        page2 = await rule_repo.list_rules(user_id=user_id, limit=2, offset=2)
        all_rules = await rule_repo.list_rules(user_id=user_id, limit=100, offset=0)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(all_rules) == 5


# -- list_rules filters -------------------------------------------------------


class TestListRulesFilters:
    """Cover list_rules filter branches (user_id=None, include_disabled)."""

    async def test_list_all_rules_no_user_filter(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        """list_rules without user_id returns all rules."""
        await rule_repo.save_rule(user_id=user_id, name="user_rule", conditions=[])
        await rule_repo.save_rule(name="preset", conditions=[], is_preset=True)
        rules = await rule_repo.list_rules()
        assert len(rules) == 2

    async def test_list_enabled_only(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        """include_disabled=False filters out disabled rules."""
        await rule_repo.save_rule(user_id=user_id, name="active", conditions=[])
        rule_b = await rule_repo.save_rule(user_id=user_id, name="inactive", conditions=[])
        await rule_repo.toggle_rule(rule_b.id)  # disable rule_b

        enabled_rules = await rule_repo.list_rules(user_id=user_id, include_disabled=False)
        all_rules = await rule_repo.list_rules(user_id=user_id, include_disabled=True)

        assert len(enabled_rules) == 1
        assert enabled_rules[0].name == "active"
        assert len(all_rules) == 2


# -- update_rule ---------------------------------------------------------------


class TestUpdateRule:
    """Cover partial update of rules (lines 103-133)."""

    async def test_update_name(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(
            user_id=user_id, name="original", conditions=[], description="desc"
        )
        updated = await rule_repo.update_rule(rule.id, name="renamed")
        assert updated is not None
        assert updated.name == "renamed"
        assert updated.description == "desc"  # unchanged

    async def test_update_description(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        updated = await rule_repo.update_rule(rule.id, description="new desc")
        assert updated is not None
        assert updated.description == "new desc"

    async def test_update_conditions(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        new_conditions = [{"field": "bp_rp", "operator": ">", "value": 3.0}]
        updated = await rule_repo.update_rule(rule.id, conditions=new_conditions)
        assert updated is not None
        assert updated.conditions == new_conditions

    async def test_update_priority(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        updated = await rule_repo.update_rule(rule.id, priority="critical")
        assert updated is not None
        assert updated.priority == "critical"

    async def test_update_enabled(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        updated = await rule_repo.update_rule(rule.id, enabled=False)
        assert updated is not None
        assert updated.enabled is False

    async def test_update_tags(self, rule_repo: RuleRepository, user_id: uuid.UUID) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        updated = await rule_repo.update_rule(rule.id, tags=["tag1", "tag2"])
        assert updated is not None
        assert updated.tags == ["tag1", "tag2"]

    async def test_update_not_found(self, rule_repo: RuleRepository) -> None:
        result = await rule_repo.update_rule(uuid.uuid4(), name="nope")
        assert result is None

    async def test_update_sets_updated_at(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        original_updated = rule.updated_at
        updated = await rule_repo.update_rule(rule.id, name="changed")
        assert updated is not None
        assert updated.updated_at is not None
        if original_updated is not None:
            assert updated.updated_at >= original_updated


# -- find_preset_by_name ------------------------------------------------------


class TestFindPresetByName:
    async def test_find_existing_preset(self, rule_repo: RuleRepository) -> None:
        await rule_repo.save_rule(name="Variable Stars", conditions=[], is_preset=True)
        found = await rule_repo.find_preset_by_name("Variable Stars")
        assert found is not None
        assert found.name == "Variable Stars"
        assert found.is_preset is True

    async def test_find_nonexistent_preset(self, rule_repo: RuleRepository) -> None:
        assert await rule_repo.find_preset_by_name("Nonexistent") is None

    async def test_find_ignores_user_rules(
        self, rule_repo: RuleRepository, user_id: uuid.UUID
    ) -> None:
        """find_preset_by_name only matches preset rules (user_id IS NULL)."""
        await rule_repo.save_rule(user_id=user_id, name="My Rule", conditions=[])
        assert await rule_repo.find_preset_by_name("My Rule") is None

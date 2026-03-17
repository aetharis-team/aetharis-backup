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

    async def test_save_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        rule = await rule_repo.save_rule(
            user_id=user_id,
            name="custom_1",
            conditions=[{"field": "bp_rp", "operator": ">", "value": 4.5}],
            priority="high",
            tags=["test"],
        )
        assert rule.id is not None
        assert rule.name == "custom_1"

    async def test_get_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        rule = await rule_repo.save_rule(
            user_id=user_id,
            name="r1",
            conditions=[],
            priority="medium",
        )
        fetched = await rule_repo.get_rule(rule.id)
        assert fetched is not None
        assert fetched.name == "r1"

    async def test_get_rule_not_found(self, rule_repo: RuleRepository):
        assert await rule_repo.get_rule(uuid.uuid4()) is None

    async def test_list_rules(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        await rule_repo.save_rule(user_id=user_id, name="r2", conditions=[])
        rules = await rule_repo.list_rules(user_id=user_id)
        assert len(rules) == 2

    async def test_list_rules_includes_global(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        await rule_repo.save_rule(user_id=None, name="global", conditions=[], is_preset=True)
        await rule_repo.save_rule(user_id=user_id, name="personal", conditions=[])
        rules = await rule_repo.list_rules(user_id=user_id)
        assert len(rules) == 2

    async def test_toggle_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        new_state = await rule_repo.toggle_rule(rule.id)
        assert new_state is False
        new_state = await rule_repo.toggle_rule(rule.id)
        assert new_state is True

    async def test_toggle_not_found(self, rule_repo: RuleRepository):
        assert await rule_repo.toggle_rule(uuid.uuid4()) is None

    async def test_delete_custom_rule(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        rule = await rule_repo.save_rule(user_id=user_id, name="r1", conditions=[])
        assert await rule_repo.delete_rule(rule.id) is True
        assert await rule_repo.get_rule(rule.id) is None

    async def test_delete_preset_blocked(self, rule_repo: RuleRepository):
        rule = await rule_repo.save_rule(name="preset", conditions=[], is_preset=True)
        assert await rule_repo.delete_rule(rule.id) is False

    async def test_delete_not_found(self, rule_repo: RuleRepository):
        assert await rule_repo.delete_rule(uuid.uuid4()) is False


# -- Rule stats (F-328) -----------------------------------------------------


class TestRuleStats:
    """F-328: RuleRepository.get_rule_stats aggregates rule counts."""

    async def test_get_rule_stats_empty(self, rule_repo: RuleRepository, user_id: uuid.UUID):
        stats = await rule_repo.get_rule_stats(user_id)
        assert stats["total"] == 0
        assert stats["enabled"] == 0
        assert stats["preset_count"] == 0
        assert stats["custom_count"] == 0

    async def test_get_rule_stats_with_data(self, rule_repo: RuleRepository, user_id: uuid.UUID):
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
    ):
        """list_rules must respect limit/offset parameters."""
        for i in range(5):
            await rule_repo.save_rule(user_id=user_id, name=f"rule_{i}", conditions=[])

        page1 = await rule_repo.list_rules(user_id=user_id, limit=2, offset=0)
        page2 = await rule_repo.list_rules(user_id=user_id, limit=2, offset=2)
        all_rules = await rule_repo.list_rules(user_id=user_id, limit=100, offset=0)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(all_rules) == 5

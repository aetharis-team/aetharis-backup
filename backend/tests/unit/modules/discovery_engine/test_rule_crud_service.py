"""Tests for RuleCRUDService -- authorization logic extracted from router."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from backend.modules.discovery_engine.rule_crud_service import RuleCRUDService
from backend.modules.discovery_engine.schemas import (
    DiscoveryRuleCreate,
    DiscoveryRuleUpdate,
    RuleConditionSchema,
)

pytestmark = pytest.mark.unit


def _make_user(role: str = "user", user_id: uuid.UUID | None = None) -> MagicMock:
    """Create a fake User with .id and .role."""
    u = MagicMock()
    u.id = user_id or uuid.uuid4()
    u.role = role
    return u


def _make_rule(
    *,
    user_id: uuid.UUID | None = None,
    is_preset: bool = False,
    enabled: bool = True,
    name: str = "test_rule",
) -> MagicMock:
    """Create a fake DiscoveryRule."""
    r = MagicMock()
    r.user_id = user_id
    r.is_preset = is_preset
    r.enabled = enabled
    r.name = name
    r.id = uuid.uuid4()
    r.description = None
    r.conditions = []
    r.priority = "medium"
    r.tags = []
    return r


def _build_service() -> tuple[RuleCRUDService, MagicMock]:
    """Build a RuleCRUDService with mocked repo and db, return (service, repo)."""
    repo = MagicMock()
    repo.get_rule = AsyncMock(return_value=None)
    repo.toggle_rule = AsyncMock(return_value=True)
    repo.update_rule = AsyncMock()
    repo.delete_rule = AsyncMock(return_value=True)
    repo.list_rules = AsyncMock(return_value=[])
    repo.save_rule = AsyncMock()
    svc = RuleCRUDService.__new__(RuleCRUDService)
    svc._repo = repo
    svc._db = AsyncMock()
    return svc, repo


# -- list_rules ----------------------------------------------------------------


class TestListRules:
    """list_rules delegates to repo and converts to response schemas."""

    @pytest.mark.asyncio
    async def test_list_rules_returns_validated_responses(self):
        """list_rules converts DB rules to DiscoveryRuleResponse."""
        svc, repo = _build_service()
        user = _make_user()
        rule = _make_rule(user_id=user.id, name="my_rule")
        repo.list_rules = AsyncMock(return_value=[rule])

        result = await svc.list_rules(user.id)

        assert len(result) == 1
        assert result[0].name == "my_rule"
        repo.list_rules.assert_awaited_once_with(user_id=user.id, limit=100, offset=0)

    @pytest.mark.asyncio
    async def test_list_rules_empty(self):
        """list_rules returns empty list when no rules exist."""
        svc, repo = _build_service()
        user = _make_user()
        repo.list_rules = AsyncMock(return_value=[])

        result = await svc.list_rules(user.id)

        assert result == []

    @pytest.mark.asyncio
    async def test_list_rules_passes_pagination(self):
        """list_rules forwards limit/offset to repo."""
        svc, repo = _build_service()
        user = _make_user()
        repo.list_rules = AsyncMock(return_value=[])

        await svc.list_rules(user.id, limit=5, offset=10)

        repo.list_rules.assert_awaited_once_with(user_id=user.id, limit=5, offset=10)


# -- create_rule ---------------------------------------------------------------


class TestCreateRule:
    """create_rule persists via repo and handles conflicts."""

    @pytest.mark.asyncio
    async def test_create_rule_success(self):
        """create_rule returns a validated response on success."""
        svc, repo = _build_service()
        user = _make_user()
        created_rule = _make_rule(user_id=user.id, name="new_rule")
        repo.save_rule = AsyncMock(return_value=created_rule)

        body = DiscoveryRuleCreate(
            name="new_rule",
            conditions=[RuleConditionSchema(field="bp_rp", operator=">", value=1.5)],
        )
        result = await svc.create_rule(body, user.id)

        assert result.name == "new_rule"
        repo.save_rule.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_create_rule_integrity_error_raises_conflict(self):
        """create_rule wraps IntegrityError as ConflictError."""
        svc, repo = _build_service()
        user = _make_user()
        repo.save_rule = AsyncMock(
            side_effect=IntegrityError("duplicate", params=None, orig=Exception())
        )

        body = DiscoveryRuleCreate(
            name="duplicate_rule",
            conditions=[RuleConditionSchema(field="bp_rp", operator=">", value=1.5)],
        )

        with pytest.raises(ConflictError, match="already exists"):
            await svc.create_rule(body, user.id)

        svc._db.rollback.assert_awaited_once()


# -- toggle_rule ---------------------------------------------------------------


class TestToggleRule:
    """Authorization checks for toggle_rule."""

    @pytest.mark.asyncio
    async def test_regression_F379_toggle_not_found(self):
        """Rule does not exist -> NotFoundError."""
        svc, repo = _build_service()
        repo.get_rule = AsyncMock(return_value=None)
        user = _make_user()
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.toggle_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.toggle_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_toggle_preset_as_non_admin_returns_not_found(self):
        """Preset rule + non-admin -> NotFoundError (ownership hides preset existence)."""
        svc, repo = _build_service()
        preset = _make_rule(user_id=None, is_preset=True)
        repo.get_rule = AsyncMock(return_value=preset)
        user = _make_user(role="user")
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.toggle_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.toggle_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_toggle_preset_as_admin(self):
        """Preset rule + admin user -> ForbiddenError (consistent with PUT/DELETE)."""
        svc, repo = _build_service()
        preset = _make_rule(user_id=None, is_preset=True)
        repo.get_rule = AsyncMock(return_value=preset)
        user = _make_user(role="admin")
        rule_id = uuid.uuid4()

        with pytest.raises(ForbiddenError):
            await svc.toggle_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.toggle_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_toggle_other_user_rule(self):
        """Rule owned by another user -> NotFoundError."""
        svc, repo = _build_service()
        other = uuid.uuid4()
        rule = _make_rule(user_id=other)
        repo.get_rule = AsyncMock(return_value=rule)
        user = _make_user()
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.toggle_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.toggle_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_toggle_own_rule(self):
        """User toggles own rule -> allowed."""
        svc, repo = _build_service()
        user = _make_user()
        rule = _make_rule(user_id=user.id)
        repo.get_rule = AsyncMock(return_value=rule)
        repo.toggle_rule = AsyncMock(return_value=True)
        rule_id = uuid.uuid4()

        result = await svc.toggle_rule(rule_id, user)

        assert result == {"enabled": True}
        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.toggle_rule.assert_awaited_once_with(rule_id)


# -- update_rule ---------------------------------------------------------------


class TestUpdateRule:
    """Authorization checks for update_rule."""

    @pytest.mark.asyncio
    async def test_regression_F379_update_not_found(self):
        """Rule does not exist -> NotFoundError."""
        svc, repo = _build_service()
        repo.get_rule = AsyncMock(return_value=None)
        user = _make_user()
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.update_rule(rule_id, DiscoveryRuleUpdate(), user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.update_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_update_preset_as_non_admin_returns_not_found(self):
        """Preset rule + non-admin -> NotFoundError (ownership hides preset existence)."""
        svc, repo = _build_service()
        preset = _make_rule(user_id=None, is_preset=True)
        repo.get_rule = AsyncMock(return_value=preset)
        user = _make_user(role="user")
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.update_rule(rule_id, DiscoveryRuleUpdate(), user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.update_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_update_preset_as_admin_forbidden(self):
        """Preset rule + admin -> ForbiddenError (presets cannot be edited)."""
        svc, repo = _build_service()
        preset = _make_rule(user_id=None, is_preset=True)
        repo.get_rule = AsyncMock(return_value=preset)
        user = _make_user(role="admin")
        rule_id = uuid.uuid4()

        with pytest.raises(ForbiddenError):
            await svc.update_rule(rule_id, DiscoveryRuleUpdate(), user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.update_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_update_other_user_rule(self):
        """Rule owned by another user -> NotFoundError."""
        svc, repo = _build_service()
        other = uuid.uuid4()
        rule = _make_rule(user_id=other)
        repo.get_rule = AsyncMock(return_value=rule)
        user = _make_user()
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.update_rule(rule_id, DiscoveryRuleUpdate(), user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.update_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_update_own_rule(self):
        """Owner updates own rule -> delegates to repo."""
        svc, repo = _build_service()
        user = _make_user()
        rule = _make_rule(user_id=user.id)
        updated_rule = MagicMock()
        repo.get_rule = AsyncMock(return_value=rule)
        repo.update_rule = AsyncMock(return_value=updated_rule)
        rule_id = uuid.uuid4()

        body = DiscoveryRuleUpdate(name="updated", description="new desc")
        result = await svc.update_rule(rule_id, body, user)

        assert result is updated_rule
        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.update_rule.assert_awaited_once_with(
            rule_id,
            name="updated",
            description="new desc",
            conditions=None,
            priority=None,
            enabled=None,
            tags=None,
        )


# -- delete_rule ---------------------------------------------------------------


class TestDeleteRule:
    """Authorization checks for delete_rule."""

    @pytest.mark.asyncio
    async def test_regression_F379_delete_not_found(self):
        """Rule does not exist -> NotFoundError."""
        svc, repo = _build_service()
        repo.get_rule = AsyncMock(return_value=None)
        user = _make_user()
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.delete_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.delete_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_delete_preset_as_non_admin_returns_not_found(self):
        """Preset rule + non-admin -> NotFoundError (ownership hides preset existence)."""
        svc, repo = _build_service()
        preset = _make_rule(user_id=None, is_preset=True)
        repo.get_rule = AsyncMock(return_value=preset)
        user = _make_user(role="user")
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.delete_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.delete_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_delete_preset_as_admin_forbidden(self):
        """Preset rule + admin -> ForbiddenError (presets cannot be deleted)."""
        svc, repo = _build_service()
        preset = _make_rule(user_id=None, is_preset=True)
        repo.get_rule = AsyncMock(return_value=preset)
        user = _make_user(role="admin")
        rule_id = uuid.uuid4()

        with pytest.raises(ForbiddenError):
            await svc.delete_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.delete_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_delete_other_user_rule(self):
        """Rule owned by another user -> NotFoundError."""
        svc, repo = _build_service()
        other = uuid.uuid4()
        rule = _make_rule(user_id=other)
        repo.get_rule = AsyncMock(return_value=rule)
        user = _make_user()
        rule_id = uuid.uuid4()

        with pytest.raises(NotFoundError):
            await svc.delete_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.delete_rule.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regression_F379_delete_own_rule(self):
        """Owner deletes own rule -> delegates to repo."""
        svc, repo = _build_service()
        user = _make_user()
        rule = _make_rule(user_id=user.id)
        repo.get_rule = AsyncMock(return_value=rule)
        rule_id = uuid.uuid4()

        await svc.delete_rule(rule_id, user)

        repo.get_rule.assert_awaited_once_with(rule_id)
        repo.delete_rule.assert_awaited_once_with(rule_id)

"""Tests for RuleCRUDService -- authorization logic extracted from router."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.core.exceptions import ForbiddenError, NotFoundError
from backend.modules.discovery_engine.rule_crud_service import RuleCRUDService
from backend.modules.discovery_engine.schemas import DiscoveryRuleUpdate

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
) -> MagicMock:
    """Create a fake DiscoveryRule."""
    r = MagicMock()
    r.user_id = user_id
    r.is_preset = is_preset
    r.enabled = enabled
    return r


def _build_service() -> tuple[RuleCRUDService, MagicMock]:
    """Build a RuleCRUDService with mocked repo, return (service, repo)."""
    repo = MagicMock()
    repo.get_rule = AsyncMock(return_value=None)
    repo.toggle_rule = AsyncMock(return_value=True)
    repo.update_rule = AsyncMock()
    repo.delete_rule = AsyncMock(return_value=True)
    svc = RuleCRUDService.__new__(RuleCRUDService)
    svc._repo = repo
    return svc, repo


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

"""Service layer for rule CRUD operations with authorization checks.

Extracts business/auth logic that was previously embedded in router handlers
(F-379: LAYER-LOGIC-IN-ROUTER).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from backend.core.exceptions import ForbiddenError, NotFoundError
from backend.modules.discovery_engine.rule_repository import RuleRepository

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.modules.discovery_engine.models import DiscoveryRule


class RuleCRUDService:
    """Encapsulates ownership and preset authorization checks for rule CRUD."""

    def __init__(self, db: AsyncSession) -> None:
        self._repo = RuleRepository(db)

    async def _get_rule_or_404(self, rule_id: uuid.UUID) -> DiscoveryRule:
        """Fetch a rule by ID or raise NotFoundError."""
        rule = await self._repo.get_rule(rule_id)
        if not rule:
            raise NotFoundError("Rule not found")
        return rule

    def _check_ownership(self, rule: DiscoveryRule, user: User) -> None:
        """Verify user can access this rule (preset=admin only, custom=owner only)."""
        if rule.user_id is None and user.role != "admin":
            raise NotFoundError("Rule not found")
        if rule.user_id is not None and rule.user_id != user.id:
            raise NotFoundError("Rule not found")

    async def toggle_rule(self, rule_id: uuid.UUID, user: User) -> dict[str, Any]:
        """Toggle a rule's enabled state with authorization check."""
        rule = await self._get_rule_or_404(rule_id)
        if rule.is_preset:
            raise ForbiddenError("Preset rules cannot be toggled")
        self._check_ownership(rule, user)
        new_state = await self._repo.toggle_rule(rule_id)
        return {"enabled": new_state}

    async def update_rule(
        self,
        rule_id: uuid.UUID,
        fields: dict[str, Any],
        user: User,
    ) -> DiscoveryRule:
        """Update a custom rule with authorization check. Presets cannot be edited."""
        rule = await self._get_rule_or_404(rule_id)
        if rule.is_preset:
            raise ForbiddenError("Preset rules cannot be edited")
        if rule.user_id != user.id:
            raise NotFoundError("Rule not found")
        updated = await self._repo.update_rule(rule_id, **fields)
        return updated  # type: ignore[return-value]  # update_rule returns DiscoveryRule when rule exists (checked above)

    async def delete_rule(self, rule_id: uuid.UUID, user: User) -> None:
        """Delete a custom rule with authorization check. Presets cannot be deleted."""
        rule = await self._get_rule_or_404(rule_id)
        if rule.is_preset:
            raise ForbiddenError("Preset rules cannot be deleted")
        if rule.user_id != user.id:
            raise NotFoundError("Rule not found")
        await self._repo.delete_rule(rule_id)

"""Service layer for rule CRUD operations with authorization checks.

Extracts business/auth logic that was previously embedded in router handlers
(F-379: LAYER-LOGIC-IN-ROUTER).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from sqlalchemy.exc import IntegrityError

from backend.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from backend.modules.discovery_engine.rule_repository import RuleRepository
from backend.modules.discovery_engine.schemas import DiscoveryRuleResponse

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from backend.core.models import User
    from backend.modules.discovery_engine.models import DiscoveryRule
    from backend.modules.discovery_engine.schemas import DiscoveryRuleCreate, DiscoveryRuleUpdate


logger = logging.getLogger(__name__)


class RuleCRUDService:
    """Encapsulates ownership and preset authorization checks for rule CRUD."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = RuleRepository(db)

    async def list_rules(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[DiscoveryRuleResponse]:
        """List all rules (preset + custom) for a user."""
        db_rules = await self._repo.list_rules(user_id=user_id, limit=limit, offset=offset)
        return [DiscoveryRuleResponse.model_validate(r, from_attributes=True) for r in db_rules]

    async def create_rule(
        self,
        body: DiscoveryRuleCreate,
        user_id: uuid.UUID,
    ) -> DiscoveryRuleResponse:
        """Create a custom discovery rule."""
        try:
            rule = await self._repo.save_rule(
                user_id=user_id,
                name=body.name,
                description=body.description,
                conditions=[c.model_dump() for c in body.conditions],
                priority=body.priority.value,
                tags=body.tags,
            )
        except IntegrityError:
            await self._db.rollback()
            raise ConflictError(f"Rule '{body.name}' already exists") from None
        return DiscoveryRuleResponse.model_validate(rule, from_attributes=True)

    async def _get_rule_or_404(self, rule_id: uuid.UUID) -> DiscoveryRule:
        """Fetch a rule by ID or raise NotFoundError."""
        rule = await self._repo.get_rule(rule_id)
        if not rule:
            raise NotFoundError("Rule not found")
        return rule

    def _check_ownership(self, rule: DiscoveryRule, user: User) -> None:
        """Verify user can access this rule (preset=admin only, custom=owner only).

        Intentionally raises NotFoundError (not ForbiddenError) to avoid
        revealing the existence of rules the user cannot access (security
        obfuscation pattern).
        """
        if rule.user_id is None and user.role != "admin":
            raise NotFoundError("Rule not found")
        if rule.user_id is not None and rule.user_id != user.id:
            raise NotFoundError("Rule not found")

    async def toggle_rule(self, rule_id: uuid.UUID, user: User) -> dict[str, Any]:
        """Toggle a rule's enabled state with authorization check."""
        rule = await self._get_rule_or_404(rule_id)
        self._check_ownership(rule, user)
        if rule.is_preset:
            raise ForbiddenError("Preset rules cannot be toggled")
        new_state = await self._repo.toggle_rule(rule_id)
        return {"enabled": new_state}

    async def update_rule(
        self,
        rule_id: uuid.UUID,
        body: DiscoveryRuleUpdate,
        user: User,
    ) -> DiscoveryRule:
        """Update a custom rule with authorization check. Presets cannot be edited."""
        rule = await self._get_rule_or_404(rule_id)
        self._check_ownership(rule, user)
        if rule.is_preset:
            raise ForbiddenError("Preset rules cannot be edited")
        fields: dict[str, Any] = {
            "name": body.name,
            "description": body.description,
            "conditions": [c.model_dump() for c in body.conditions] if body.conditions else None,
            "priority": body.priority.value if body.priority else None,
            "enabled": body.enabled,
            "tags": body.tags,
        }
        updated = await self._repo.update_rule(rule_id, **fields)
        return updated  # type: ignore[return-value]  # update_rule returns DiscoveryRule when rule exists (checked above)

    async def delete_rule(self, rule_id: uuid.UUID, user: User) -> None:
        """Delete a custom rule with authorization check. Presets cannot be deleted."""
        rule = await self._get_rule_or_404(rule_id)
        self._check_ownership(rule, user)
        if rule.is_preset:
            raise ForbiddenError("Preset rules cannot be deleted")
        await self._repo.delete_rule(rule_id)

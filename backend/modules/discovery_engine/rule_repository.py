"""Rule persistence repository for the Discovery Engine."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from backend.modules.discovery_engine.models import DiscoveryRule

if TYPE_CHECKING:
    import uuid as uuid_mod

    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class RuleRepository:
    """Async CRUD repository for discovery rules."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_rule_stats(self, user_id: uuid_mod.UUID) -> dict[str, int]:
        """Aggregate rule counts (total, enabled, preset, custom) for a user."""
        rules = await self.list_rules(user_id=user_id)
        preset_count = sum(1 for r in rules if r.is_preset)
        custom_count = sum(1 for r in rules if not r.is_preset)
        enabled_count = sum(1 for r in rules if r.enabled)
        return {
            "total": preset_count + custom_count,
            "enabled": enabled_count,
            "preset_count": preset_count,
            "custom_count": custom_count,
        }

    async def save_rule(
        self,
        *,
        user_id: uuid_mod.UUID | None = None,
        name: str,
        description: str | None = None,
        conditions: list[dict[str, Any]],
        priority: str = "medium",
        tags: list[str] | None = None,
        is_preset: bool = False,
    ) -> DiscoveryRule:
        """Save a discovery rule to the database."""
        rule = DiscoveryRule(
            user_id=user_id,
            name=name,
            description=description,
            conditions=conditions,
            priority=priority,
            tags=tags or [],
            is_preset=is_preset,
        )
        self._session.add(rule)
        await self._session.commit()
        await self._session.refresh(rule)
        return rule

    async def get_rule(self, rule_id: uuid_mod.UUID) -> DiscoveryRule | None:
        """Get a rule by ID."""
        result = await self._session.execute(
            select(DiscoveryRule).where(DiscoveryRule.id == rule_id)
        )
        return result.scalar_one_or_none()

    async def list_rules(
        self,
        *,
        user_id: uuid_mod.UUID | None = None,
        include_disabled: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> list[DiscoveryRule]:
        """List rules, optionally filtered by user and enabled state."""
        query = select(DiscoveryRule)
        if user_id is not None:
            query = query.where(
                (DiscoveryRule.user_id == user_id) | (DiscoveryRule.user_id.is_(None))
            )
        if not include_disabled:
            query = query.where(DiscoveryRule.enabled.is_(True))
        query = query.order_by(DiscoveryRule.created_at.desc()).limit(limit).offset(offset)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def toggle_rule(self, rule_id: uuid_mod.UUID) -> bool | None:
        """Toggle rule enabled state. Returns new state or None if not found."""
        rule = await self.get_rule(rule_id)
        if not rule:
            return None
        rule.enabled = not rule.enabled
        rule.updated_at = datetime.now(UTC)
        await self._session.commit()
        return rule.enabled

    async def update_rule(
        self,
        rule_id: uuid_mod.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        conditions: list[dict[str, Any]] | None = None,
        priority: str | None = None,
        enabled: bool | None = None,
        tags: list[str] | None = None,
    ) -> DiscoveryRule | None:
        """Partial update of a custom rule. Returns None if not found."""
        rule = await self.get_rule(rule_id)
        if not rule:
            return None
        if name is not None:
            rule.name = name
        if description is not None:
            rule.description = description
        if conditions is not None:
            rule.conditions = conditions  # type: ignore[assignment]  # SQLAlchemy JSON column accepts list[dict] at runtime
        if priority is not None:
            rule.priority = priority
        if enabled is not None:
            rule.enabled = enabled
        if tags is not None:
            rule.tags = tags
        rule.updated_at = datetime.now(UTC)
        await self._session.commit()
        await self._session.refresh(rule)
        return rule

    async def find_preset_by_name(self, name: str) -> DiscoveryRule | None:
        """Find a preset rule (user_id IS NULL) by name."""
        result = await self._session.execute(
            select(DiscoveryRule)
            .where(DiscoveryRule.name == name, DiscoveryRule.user_id.is_(None))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def delete_rule(self, rule_id: uuid_mod.UUID) -> bool:
        """Delete a custom rule. Returns False if not found or is a preset."""
        rule = await self.get_rule(rule_id)
        if not rule or rule.is_preset:
            return False
        await self._session.delete(rule)
        await self._session.commit()
        return True

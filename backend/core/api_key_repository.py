"""API key resolution repository for Aetharis."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import or_, select

from backend.core.models import ApiKey, User

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class ApiKeyRepository:
    """Async repository for API key lookups."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def resolve_user_by_key_hash(self, key_hash: str) -> User | None:
        """Find active user by API key hash.

        Returns the User if the key is valid, active, not expired, and the
        associated user is active. Returns None otherwise.
        """
        now = datetime.now(UTC)
        result = await self._session.execute(
            select(ApiKey).where(
                ApiKey.key_hash == key_hash,
                ApiKey.is_active.is_(True),
                or_(ApiKey.expires_at.is_(None), ApiKey.expires_at > now),
            )
        )
        api_key_row = result.scalar_one_or_none()
        if not api_key_row:
            return None
        user_result = await self._session.execute(
            select(User).where(User.id == api_key_row.user_id)
        )
        user = user_result.scalar_one_or_none()
        if not user or not user.is_active:
            return None
        return user

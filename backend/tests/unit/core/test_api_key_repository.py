"""Tests for backend.core.api_key_repository."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

if TYPE_CHECKING:
    from datetime import datetime

import pytest

from backend.core.api_key_repository import ApiKeyRepository

pytestmark = pytest.mark.unit


def _make_api_key_row(
    *,
    user_id: uuid.UUID | None = None,
    is_active: bool = True,
    expires_at: datetime | None = None,
) -> MagicMock:
    row = MagicMock()
    row.user_id = user_id or uuid.uuid4()
    row.is_active = is_active
    row.expires_at = expires_at
    return row


def _make_user(*, role: str = "user", is_active: bool = True) -> MagicMock:
    user = MagicMock()
    user.role = role
    user.is_active = is_active
    user.id = uuid.uuid4()
    return user


def _make_session(
    api_key_row: MagicMock | None = None,
    user: MagicMock | None = None,
) -> AsyncMock:
    """Mock AsyncSession returning api_key_row then user on successive execute calls."""
    session = AsyncMock()
    results: list[MagicMock] = []

    # First execute: ApiKey query
    key_result = MagicMock()
    key_result.scalar_one_or_none.return_value = api_key_row
    results.append(key_result)

    # Second execute: User query (only if api_key_row is not None)
    if api_key_row is not None:
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = user
        results.append(user_result)

    session.execute = AsyncMock(side_effect=results)
    return session


class TestApiKeyRepositoryResolveUser:
    """ApiKeyRepository.resolve_user_by_key_hash."""

    @pytest.mark.anyio
    async def test_valid_key_returns_user(self) -> None:
        user = _make_user(role="premium")
        api_key_row = _make_api_key_row(user_id=user.id)
        session = _make_session(api_key_row=api_key_row, user=user)

        repo = ApiKeyRepository(session)
        result = await repo.resolve_user_by_key_hash("abc123hash")

        assert result is user
        assert session.execute.call_count == 2

    @pytest.mark.anyio
    async def test_invalid_key_hash_returns_none(self) -> None:
        session = _make_session(api_key_row=None)

        repo = ApiKeyRepository(session)
        result = await repo.resolve_user_by_key_hash("nonexistent")

        assert result is None
        assert session.execute.call_count == 1

    @pytest.mark.anyio
    async def test_inactive_user_returns_none(self) -> None:
        user = _make_user(is_active=False)
        api_key_row = _make_api_key_row(user_id=user.id)
        session = _make_session(api_key_row=api_key_row, user=user)

        repo = ApiKeyRepository(session)
        result = await repo.resolve_user_by_key_hash("abc123hash")

        assert result is None

    @pytest.mark.anyio
    async def test_no_user_found_returns_none(self) -> None:
        api_key_row = _make_api_key_row()
        session = _make_session(api_key_row=api_key_row, user=None)

        repo = ApiKeyRepository(session)
        result = await repo.resolve_user_by_key_hash("abc123hash")

        assert result is None

    @pytest.mark.anyio
    async def test_expired_key_not_returned_by_query(self) -> None:
        """Expired keys are filtered out at the SQL level (WHERE clause).
        This test verifies the repository works when SQL returns None for expired keys."""
        session = _make_session(api_key_row=None)

        repo = ApiKeyRepository(session)
        result = await repo.resolve_user_by_key_hash("expired-key-hash")

        assert result is None

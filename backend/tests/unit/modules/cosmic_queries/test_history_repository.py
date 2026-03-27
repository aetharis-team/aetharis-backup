"""Tests for HistoryRepository -- CRUD operations on QueryHistory."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import NotFoundError
from backend.modules.cosmic_queries.history_repository import HistoryRepository
from backend.modules.cosmic_queries.models import QueryHistory


@pytest.fixture
def repo(test_session: AsyncSession) -> HistoryRepository:
    """HistoryRepository bound to the test session."""
    return HistoryRepository(test_session)


async def _seed_entries(
    session: AsyncSession,
    user_id: uuid.UUID,
    count: int,
    *,
    all_favorites: bool = False,
    first_favorite: bool = False,
) -> list[QueryHistory]:
    """Insert ``count`` history entries for a user."""
    base_time = datetime(2025, 1, 1, tzinfo=UTC)
    entries: list[QueryHistory] = []
    for i in range(count):
        is_fav = all_favorites or (first_favorite and i == 0)
        e = QueryHistory(
            user_id=user_id,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=i,
            display_label=f"q{i}",
            created_at=base_time + timedelta(minutes=i),
            is_favorite=is_fav,
        )
        session.add(e)
        entries.append(e)
    await session.commit()
    return entries


class TestGetActiveCount:
    async def test_empty(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        count = await repo.get_active_count(user_id)
        assert count == 0

    async def test_counts_active_only(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 3)
        entries[0].is_archived = True
        await test_session.commit()
        count = await repo.get_active_count(user_id)
        assert count == 2


class TestGetOldestNonFavorite:
    async def test_returns_oldest(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 3)
        oldest = await repo.get_oldest_non_favorite(user_id)
        assert oldest is not None
        assert oldest.id == entries[0].id

    async def test_skips_favorites(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 3, first_favorite=True)
        oldest = await repo.get_oldest_non_favorite(user_id)
        assert oldest is not None
        assert oldest.id == entries[1].id

    async def test_returns_none_when_all_favorites(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        await _seed_entries(test_session, user_id, 3, all_favorites=True)
        oldest = await repo.get_oldest_non_favorite(user_id)
        assert oldest is None

    async def test_returns_none_when_empty(
        self,
        repo: HistoryRepository,
        user_id: uuid.UUID,
    ) -> None:
        oldest = await repo.get_oldest_non_favorite(user_id)
        assert oldest is None


class TestCreate:
    async def test_create_entry(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        entry = await repo.create(
            user_id=user_id,
            catalog_type="single",
            catalog_name="gaia",
            query_params={"ra": 10.0},
            result_count=42,
            display_label="test query",
        )
        assert entry.id is not None
        assert entry.result_count == 42
        assert entry.display_label == "test query"
        assert entry.is_archived is False
        assert entry.is_favorite is False

    async def test_create_with_summary(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        summary = {"count": 10, "catalog": "gaia"}
        entry = await repo.create(
            user_id=user_id,
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=10,
            display_label="test",
            result_summary=summary,
        )
        assert entry.result_summary == summary


class TestArchive:
    async def test_archive_entry(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        await repo.archive(entries[0].id, user_id)
        await test_session.refresh(entries[0])
        assert entries[0].is_archived is True

    async def test_archive_not_found(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        with pytest.raises(NotFoundError):
            await repo.archive(uuid.uuid4(), user_id)

    async def test_archive_already_archived(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        entries[0].is_archived = True
        await test_session.commit()
        with pytest.raises(NotFoundError):
            await repo.archive(entries[0].id, user_id)


class TestArchiveById:
    async def test_archive_by_id(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        await repo.archive_by_id(entries[0].id)
        await test_session.refresh(entries[0])
        assert entries[0].is_archived is True

    async def test_archive_by_id_not_found(
        self, repo: HistoryRepository, user_id: uuid.UUID
    ) -> None:
        with pytest.raises(NotFoundError):
            await repo.archive_by_id(uuid.uuid4())

    async def test_archive_by_id_already_archived(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        entries[0].is_archived = True
        await test_session.commit()
        with pytest.raises(NotFoundError):
            await repo.archive_by_id(entries[0].id)


class TestList:
    async def test_list_empty(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        result = await repo.list(user_id)
        assert result == []

    async def test_list_excludes_archived(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 3)
        entries[0].is_archived = True
        await test_session.commit()
        result = await repo.list(user_id)
        assert len(result) == 2

    async def test_list_with_limit(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        await _seed_entries(test_session, user_id, 5)
        result = await repo.list(user_id, limit=2)
        assert len(result) == 2

    async def test_list_with_offset(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        await _seed_entries(test_session, user_id, 5)
        result = await repo.list(user_id, offset=3)
        assert len(result) == 2

    async def test_list_with_search(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        await _seed_entries(test_session, user_id, 5)
        result = await repo.list(user_id, search="q2")
        assert len(result) == 1
        assert result[0].display_label == "q2"

    async def test_list_ordered_by_created_at_desc(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        await _seed_entries(test_session, user_id, 3)
        result = await repo.list(user_id)
        assert result[0].display_label == "q2"  # newest first
        assert result[-1].display_label == "q0"


class TestToggleFavorite:
    async def test_toggle_on(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        is_fav = await repo.toggle_favorite(entries[0].id, user_id)
        assert is_fav is True

    async def test_toggle_off(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        await repo.toggle_favorite(entries[0].id, user_id)  # on
        is_fav = await repo.toggle_favorite(entries[0].id, user_id)  # off
        assert is_fav is False

    async def test_toggle_not_found(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        with pytest.raises(NotFoundError):
            await repo.toggle_favorite(uuid.uuid4(), user_id)


class TestRename:
    async def test_rename_entry(
        self,
        repo: HistoryRepository,
        test_session: AsyncSession,
        user_id: uuid.UUID,
    ) -> None:
        entries = await _seed_entries(test_session, user_id, 1)
        updated = await repo.rename(entries[0].id, user_id, "new label")
        assert updated.display_label == "new label"

    async def test_rename_not_found(self, repo: HistoryRepository, user_id: uuid.UUID) -> None:
        with pytest.raises(NotFoundError):
            await repo.rename(uuid.uuid4(), user_id, "label")

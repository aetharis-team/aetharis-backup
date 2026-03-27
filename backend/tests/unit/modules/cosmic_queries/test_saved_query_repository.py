"""Tests for SavedQueryRepository -- CRUD operations on SavedQuery."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import NotFoundError
from backend.modules.cosmic_queries.saved_query_repository import SavedQueryRepository


@pytest.fixture
def repo(test_session: AsyncSession) -> SavedQueryRepository:
    """SavedQueryRepository bound to the test session."""
    return SavedQueryRepository(test_session)


class TestList:
    async def test_list_empty(self, repo: SavedQueryRepository, user_id: uuid.UUID) -> None:
        result = await repo.list(user_id)
        assert result == []

    async def test_list_returns_user_queries(
        self, repo: SavedQueryRepository, user_id: uuid.UUID
    ) -> None:
        await repo.create(
            user_id=user_id,
            name="query1",
            description=None,
            query_params={"ra": 10.0},
        )
        await repo.create(
            user_id=user_id,
            name="query2",
            description="a description",
            query_params={"ra": 20.0},
        )
        result = await repo.list(user_id)
        assert len(result) == 2

    async def test_list_ordered_by_created_at_desc(
        self, repo: SavedQueryRepository, user_id: uuid.UUID
    ) -> None:
        await repo.create(
            user_id=user_id,
            name="first",
            description=None,
            query_params={},
        )
        await repo.create(
            user_id=user_id,
            name="second",
            description=None,
            query_params={},
        )
        result = await repo.list(user_id)
        assert result[0].name == "second"  # newest first
        assert result[1].name == "first"


class TestCreate:
    async def test_create_query(self, repo: SavedQueryRepository, user_id: uuid.UUID) -> None:
        sq = await repo.create(
            user_id=user_id,
            name="bright stars",
            description="Stars with mag < 10",
            query_params={"ra": 10.0, "dec": 41.0},
        )
        assert sq.id is not None
        assert sq.name == "bright stars"
        assert sq.description == "Stars with mag < 10"
        assert sq.query_params == {"ra": 10.0, "dec": 41.0}

    async def test_create_without_description(
        self, repo: SavedQueryRepository, user_id: uuid.UUID
    ) -> None:
        sq = await repo.create(
            user_id=user_id,
            name="no desc",
            description=None,
            query_params={},
        )
        assert sq.description is None


class TestDelete:
    async def test_delete_query(self, repo: SavedQueryRepository, user_id: uuid.UUID) -> None:
        sq = await repo.create(
            user_id=user_id,
            name="to_delete",
            description=None,
            query_params={},
        )
        await repo.delete(sq.id, user_id)
        result = await repo.list(user_id)
        assert len(result) == 0

    async def test_delete_not_found(self, repo: SavedQueryRepository, user_id: uuid.UUID) -> None:
        with pytest.raises(NotFoundError):
            await repo.delete(uuid.uuid4(), user_id)

    async def test_delete_wrong_user(
        self,
        repo: SavedQueryRepository,
        user_id: uuid.UUID,
        make_user,
    ) -> None:
        sq = await repo.create(
            user_id=user_id,
            name="owned_by_user",
            description=None,
            query_params={},
        )
        other_user_id = await make_user("other@test.com")
        with pytest.raises(NotFoundError):
            await repo.delete(sq.id, other_user_id)

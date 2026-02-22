"""Tests for cosmic_queries database schema -- tables, FK, constraints."""

import uuid

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

import backend.modules.cosmic_queries.models as _  # noqa: F401  register tables


@pytest.fixture
async def inspector(test_engine: AsyncEngine):
    """Return a SQLAlchemy inspector bound to the test engine."""
    async with test_engine.connect() as conn:
        insp = await conn.run_sync(lambda sync_conn: inspect(sync_conn))
        yield insp


class TestQueryHistoryTable:
    """cq_query_history table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "cq_query_history" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {
                    c["name"] for c in inspect(sync_conn).get_columns("cq_query_history")
                }
            )
        expected = {
            "id",
            "user_id",
            "catalog_type",
            "catalog_name",
            "query_params",
            "result_count",
            "result_summary",
            "display_label",
            "is_favorite",
            "created_at",
        }
        assert expected.issubset(cols)

    @pytest.mark.anyio
    async def test_default_is_favorite_false(self, test_session: AsyncSession):
        from backend.modules.cosmic_queries.models import QueryHistory

        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={"ra": 10.0},
            result_count=10,
            display_label="Gaia query",
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert entry.is_favorite is False


class TestSavedQueriesTable:
    """cq_saved_queries table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "cq_saved_queries" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {
                    c["name"] for c in inspect(sync_conn).get_columns("cq_saved_queries")
                }
            )
        expected = {
            "id",
            "user_id",
            "name",
            "description",
            "query_params",
            "created_at",
            "updated_at",
        }
        assert expected.issubset(cols)

    @pytest.mark.anyio
    async def test_unique_constraint_user_name(self, test_session: AsyncSession):
        """Same user cannot have two saved queries with the same name."""
        from backend.modules.cosmic_queries.models import SavedQuery

        user_id = uuid.uuid4()
        sq1 = SavedQuery(user_id=user_id, name="my_query", query_params={})
        test_session.add(sq1)
        await test_session.commit()

        sq2 = SavedQuery(user_id=user_id, name="my_query", query_params={})
        test_session.add(sq2)
        with pytest.raises(Exception):  # noqa: B017
            await test_session.flush()

    @pytest.mark.anyio
    async def test_different_users_same_name_ok(self, test_session: AsyncSession):
        """Different users CAN have saved queries with the same name."""
        from backend.modules.cosmic_queries.models import SavedQuery

        for _i in range(2):
            sq = SavedQuery(user_id=uuid.uuid4(), name="my_query", query_params={})
            test_session.add(sq)
        await test_session.commit()


class TestForeignKeys:
    """FK constraints towards users table."""

    @pytest.mark.anyio
    async def test_query_history_fk_user(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("cq_query_history")
            )
        user_fks = [fk for fk in fks if fk["referred_table"] == "users"]
        assert len(user_fks) == 1
        assert "user_id" in user_fks[0]["constrained_columns"]

    @pytest.mark.anyio
    async def test_saved_queries_fk_user(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("cq_saved_queries")
            )
        user_fks = [fk for fk in fks if fk["referred_table"] == "users"]
        assert len(user_fks) == 1
        assert "user_id" in user_fks[0]["constrained_columns"]

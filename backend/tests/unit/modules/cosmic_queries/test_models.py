"""Tests for cosmic_queries ORM models -- CRUD operations."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.cosmic_queries.models import QueryHistory, SavedQuery


class TestQueryHistoryCRUD:
    """CRUD operations on QueryHistory."""

    @pytest.mark.anyio
    async def test_insert_and_read(self, test_session: AsyncSession):
        uid = uuid.uuid4()
        entry = QueryHistory(
            user_id=uid,
            catalog_type="single",
            catalog_name="gaia",
            query_params={"ra": 10.5, "dec": 41.3},
            result_count=42,
            display_label="Gaia @ M31",
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)

        result = await test_session.execute(select(QueryHistory).where(QueryHistory.id == entry.id))
        row = result.scalar_one()
        assert row.catalog_name == "gaia"
        assert row.result_count == 42

    @pytest.mark.anyio
    async def test_auto_uuid(self, test_session: AsyncSession):
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="2mass",
            query_params={},
            result_count=0,
            display_label="test",
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert isinstance(entry.id, uuid.UUID)

    @pytest.mark.anyio
    async def test_auto_created_at(self, test_session: AsyncSession):
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="sdss",
            query_params={},
            result_count=0,
            display_label="test",
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert entry.created_at is not None
        assert isinstance(entry.created_at, datetime)

    @pytest.mark.anyio
    async def test_json_params_stored(self, test_session: AsyncSession):
        params = {"ra": 180.0, "dec": -45.0, "radius": 0.5, "catalogs": ["gaia", "sdss"]}
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="multi",
            catalog_name="multi",
            query_params=params,
            result_count=100,
            display_label="multi query",
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert entry.query_params["ra"] == 180.0
        assert entry.query_params["catalogs"] == ["gaia", "sdss"]

    @pytest.mark.anyio
    async def test_filter_by_user(self, test_session: AsyncSession):
        uid1, uid2 = uuid.uuid4(), uuid.uuid4()
        for uid, count in [(uid1, 3), (uid2, 1)]:
            for i in range(count):
                test_session.add(
                    QueryHistory(
                        user_id=uid,
                        catalog_type="single",
                        catalog_name="gaia",
                        query_params={},
                        result_count=i,
                        display_label=f"q{i}",
                    )
                )
        await test_session.commit()

        result = await test_session.execute(
            select(QueryHistory).where(QueryHistory.user_id == uid1)
        )
        assert len(result.scalars().all()) == 3

    @pytest.mark.anyio
    async def test_filter_by_catalog(self, test_session: AsyncSession):
        uid = uuid.uuid4()
        for cat in ["gaia", "gaia", "sdss"]:
            test_session.add(
                QueryHistory(
                    user_id=uid,
                    catalog_type="single",
                    catalog_name=cat,
                    query_params={},
                    result_count=0,
                    display_label=f"{cat} q",
                )
            )
        await test_session.commit()

        result = await test_session.execute(
            select(QueryHistory).where(QueryHistory.catalog_name == "gaia")
        )
        assert len(result.scalars().all()) == 2

    @pytest.mark.anyio
    async def test_result_summary_nullable(self, test_session: AsyncSession):
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=0,
            display_label="test",
            result_summary=None,
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert entry.result_summary is None

    @pytest.mark.anyio
    async def test_is_archived_defaults_false(self, test_session: AsyncSession):
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=0,
            display_label="test",
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert entry.is_archived is False

    @pytest.mark.anyio
    async def test_is_archived_set_true(self, test_session: AsyncSession):
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=0,
            display_label="test",
            is_archived=True,
        )
        test_session.add(entry)
        await test_session.commit()
        await test_session.refresh(entry)
        assert entry.is_archived is True

    @pytest.mark.anyio
    async def test_filter_by_archived(self, test_session: AsyncSession):
        uid = uuid.uuid4()
        test_session.add(
            QueryHistory(
                user_id=uid,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=0,
                display_label="active",
                is_archived=False,
            )
        )
        test_session.add(
            QueryHistory(
                user_id=uid,
                catalog_type="single",
                catalog_name="gaia",
                query_params={},
                result_count=0,
                display_label="archived",
                is_archived=True,
            )
        )
        await test_session.commit()

        result = await test_session.execute(
            select(QueryHistory).where(
                QueryHistory.user_id == uid,
                QueryHistory.is_archived == False,  # noqa: E712
            )
        )
        active = result.scalars().all()
        assert len(active) == 1
        assert active[0].display_label == "active"

    @pytest.mark.anyio
    async def test_delete(self, test_session: AsyncSession):
        entry = QueryHistory(
            user_id=uuid.uuid4(),
            catalog_type="single",
            catalog_name="gaia",
            query_params={},
            result_count=0,
            display_label="del",
        )
        test_session.add(entry)
        await test_session.commit()

        await test_session.delete(entry)
        await test_session.commit()

        result = await test_session.execute(select(QueryHistory).where(QueryHistory.id == entry.id))
        assert result.scalar_one_or_none() is None


class TestSavedQueryCRUD:
    """CRUD operations on SavedQuery."""

    @pytest.mark.anyio
    async def test_insert_and_read(self, test_session: AsyncSession):
        sq = SavedQuery(
            user_id=uuid.uuid4(),
            name="bright_stars",
            description="Stars brighter than mag 6",
            query_params={"ra": 0, "dec": 0, "radius": 1.0},
        )
        test_session.add(sq)
        await test_session.commit()
        await test_session.refresh(sq)

        result = await test_session.execute(select(SavedQuery).where(SavedQuery.id == sq.id))
        row = result.scalar_one()
        assert row.name == "bright_stars"
        assert row.description == "Stars brighter than mag 6"

    @pytest.mark.anyio
    async def test_unique_name_per_user(self, test_session: AsyncSession):
        uid = uuid.uuid4()
        sq1 = SavedQuery(user_id=uid, name="dup", query_params={})
        test_session.add(sq1)
        await test_session.commit()

        sq2 = SavedQuery(user_id=uid, name="dup", query_params={})
        test_session.add(sq2)
        with pytest.raises(Exception):  # noqa: B017
            await test_session.flush()

    @pytest.mark.anyio
    async def test_same_name_different_users(self, test_session: AsyncSession):
        for _ in range(2):
            test_session.add(SavedQuery(user_id=uuid.uuid4(), name="shared_name", query_params={}))
        await test_session.commit()

        result = await test_session.execute(
            select(SavedQuery).where(SavedQuery.name == "shared_name")
        )
        assert len(result.scalars().all()) == 2

    @pytest.mark.anyio
    async def test_update(self, test_session: AsyncSession):
        sq = SavedQuery(
            user_id=uuid.uuid4(),
            name="old_name",
            query_params={"ra": 0},
        )
        test_session.add(sq)
        await test_session.commit()

        sq.name = "new_name"
        sq.updated_at = datetime.now(UTC)
        await test_session.commit()
        await test_session.refresh(sq)

        assert sq.name == "new_name"
        assert sq.updated_at is not None

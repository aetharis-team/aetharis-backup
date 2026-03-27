"""Tests for POIRepository -- CRUD, batch, filtering, stats."""

import uuid
from unittest.mock import patch

import pytest
from sqlalchemy.exc import DataError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.discovery_engine.models import POI, DiscoveryRule
from backend.modules.discovery_engine.poi_repository import POIRepository


@pytest.fixture
async def repo(test_session: AsyncSession) -> POIRepository:
    """POIRepository bound to test session."""
    return POIRepository(test_session)


# -- POI CRUD ---------------------------------------------------------------


class TestPOICrud:
    """Create, read, update, delete POIs."""

    async def test_create_poi(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="Gaia DR3 111",
            rule_id=db_rule.id,
            rule_name="test_rule",
            score=75.0,
            ra=180.0,
            dec=45.0,
            source_data={"phot_g_mean_mag": 14.5},
        )
        assert poi.id is not None
        assert poi.status == "new"
        assert poi.score == 75.0

    async def test_get_poi(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        fetched = await repo.get_poi(poi.id)
        assert fetched is not None
        assert fetched.source_id == "s1"

    async def test_get_poi_not_found(self, repo: POIRepository) -> None:
        assert await repo.get_poi(uuid.uuid4()) is None

    async def test_update_status(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        result = await repo.update_poi_status(poi.id, "reviewed", notes="OK")
        assert result is True
        updated = await repo.get_poi(poi.id)
        assert updated is not None
        assert updated.status == "reviewed"
        assert updated.notes == "OK"
        assert updated.updated_at is not None

    async def test_update_status_not_found(self, repo: POIRepository) -> None:
        assert await repo.update_poi_status(uuid.uuid4(), "reviewed") is False

    async def test_update_interpretation(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        result = await repo.update_poi_interpretation(poi.id, "Likely white dwarf")
        assert result is True
        updated = await repo.get_poi(poi.id)
        assert updated is not None
        assert updated.interpretation == "Likely white dwarf"

    async def test_update_interpretation_not_found(self, repo: POIRepository) -> None:
        assert await repo.update_poi_interpretation(uuid.uuid4(), "x") is False

    async def test_delete_poi(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        assert await repo.delete_poi(poi.id) is True
        assert await repo.get_poi(poi.id) is None

    async def test_delete_poi_not_found(self, repo: POIRepository) -> None:
        assert await repo.delete_poi(uuid.uuid4()) is False


# -- Batch creation ----------------------------------------------------------


class TestBatchCreation:
    """Batch POI creation with deduplication."""

    async def test_batch_create(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        data = [
            {
                "source_id": f"s{i}",
                "rule_id": db_rule.id,
                "rule_name": "r",
                "ra": i * 10.0,
                "dec": i * 5.0,
                "source_data": {},
            }
            for i in range(3)
        ]
        count = await repo.create_pois_batch(data, user_id=user_id)
        assert count == 3

    async def test_batch_skips_duplicates(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        data = [
            {
                "source_id": "dup",
                "rule_id": db_rule.id,
                "rule_name": "r",
                "ra": 10.0,
                "dec": 20.0,
                "source_data": {},
            },
        ]
        count1 = await repo.create_pois_batch(data, user_id=user_id)
        assert count1 == 1
        count2 = await repo.create_pois_batch(data, user_id=user_id)
        assert count2 == 0

    async def test_regression_issue20a_non_integrity_error_continues_batch(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        """ISSUE-20-A: non-IntegrityError SQLAlchemyError must not abort the whole batch.

        The second item should still be created even if the first flush raises DataError.
        """
        good = {
            "source_id": "good",
            "rule_id": db_rule.id,
            "rule_name": "r",
            "ra": 1.0,
            "dec": 1.0,
            "source_data": {},
        }
        bad = {
            "source_id": "bad",
            "rule_id": db_rule.id,
            "rule_name": "r",
            "ra": 2.0,
            "dec": 2.0,
            "source_data": {},
        }
        flush_call_count = 0
        original_flush = repo._session.flush

        async def patched_flush(*args, **kwargs):
            nonlocal flush_call_count
            flush_call_count += 1
            if flush_call_count == 1:
                raise DataError("simulated data error", params=None, orig=Exception("orig"))
            return await original_flush(*args, **kwargs)

        with patch.object(repo._session, "flush", side_effect=patched_flush):
            count = await repo.create_pois_batch([bad, good], user_id=user_id)

        assert count == 1


# -- Bulk operations (pre-filter + bulk create) ------------------------------


class TestBulkOperations:
    """filter_existing_source_ids and bulk_create_pois (issue #449)."""

    async def test_filter_existing_source_ids_returns_existing(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        await repo.create_poi(
            user_id=user_id,
            source_id="exists-1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=1.0,
            dec=1.0,
            source_data={},
        )
        await repo.create_poi(
            user_id=user_id,
            source_id="exists-2",
            rule_id=db_rule.id,
            rule_name="r",
            ra=2.0,
            dec=2.0,
            source_data={},
        )

        result = await repo.filter_existing_source_ids(["exists-1", "exists-2", "new-1"], user_id)
        assert result == {"exists-1", "exists-2"}

    async def test_filter_existing_source_ids_empty_input(
        self, repo: POIRepository, user_id: uuid.UUID
    ) -> None:
        result = await repo.filter_existing_source_ids([], user_id)
        assert result == set()

    async def test_filter_existing_source_ids_different_user(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        await repo.create_poi(
            user_id=user_id,
            source_id="user-a-poi",
            rule_id=db_rule.id,
            rule_name="r",
            ra=1.0,
            dec=1.0,
            source_data={},
        )
        other_user = uuid.uuid4()
        result = await repo.filter_existing_source_ids(["user-a-poi"], other_user)
        assert result == set()

    async def test_bulk_create_pois_creates_multiple(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        pois = [
            POI(
                user_id=user_id,
                source_id=f"bulk-{i}",
                rule_id=db_rule.id,
                rule_name="r",
                ra=i * 10.0,
                dec=i * 5.0,
                source_data={},
                anomalies=[],
            )
            for i in range(3)
        ]
        result = await repo.bulk_create_pois(pois)
        assert len(result) == 3
        assert all(p.id is not None for p in result)

    async def test_bulk_create_pois_empty_list(self, repo: POIRepository) -> None:
        result = await repo.bulk_create_pois([])
        assert result == []


# -- Listing and filtering --------------------------------------------------


class TestListAndFilter:
    """POI listing with filters."""

    async def test_list_pois(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        for i in range(3):
            await repo.create_poi(
                user_id=user_id,
                source_id=f"s{i}",
                rule_id=db_rule.id,
                rule_name="r",
                score=float(i * 30),
                ra=0,
                dec=0,
                source_data={},
            )
        pois = await repo.list_pois(user_id=user_id)
        assert len(pois) == 3
        # Default order: score desc
        assert pois[0].score >= pois[1].score >= pois[2].score

    async def test_list_filter_status(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        await repo.update_poi_status(poi.id, "reviewed")
        await repo.create_poi(
            user_id=user_id,
            source_id="s2",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        reviewed = await repo.list_pois(user_id=user_id, status="reviewed")
        assert len(reviewed) == 1

    async def test_list_filter_min_score(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        await repo.create_poi(
            user_id=user_id,
            source_id="lo",
            rule_id=db_rule.id,
            rule_name="r",
            score=20,
            ra=0,
            dec=0,
            source_data={},
        )
        await repo.create_poi(
            user_id=user_id,
            source_id="hi",
            rule_id=db_rule.id,
            rule_name="r",
            score=80,
            ra=0,
            dec=0,
            source_data={},
        )
        pois = await repo.list_pois(user_id=user_id, min_score=50)
        assert len(pois) == 1
        assert pois[0].source_id == "hi"

    async def test_list_pagination(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        for i in range(5):
            await repo.create_poi(
                user_id=user_id,
                source_id=f"s{i}",
                rule_id=db_rule.id,
                rule_name="r",
                ra=0,
                dec=0,
                source_data={},
            )
        page1 = await repo.list_pois(user_id=user_id, limit=2, offset=0)
        page2 = await repo.list_pois(user_id=user_id, limit=2, offset=2)
        assert len(page1) == 2
        assert len(page2) == 2

    async def test_list_other_user_isolated(
        self, repo: POIRepository, db_rule: DiscoveryRule, make_user
    ) -> None:
        user1 = await make_user()
        user2 = await make_user()
        await repo.create_poi(
            user_id=user1,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        pois = await repo.list_pois(user_id=user2)
        assert len(pois) == 0


# -- Stats -------------------------------------------------------------------


class TestStats:
    """POI statistics."""

    async def test_stats_empty(self, repo: POIRepository, user_id: uuid.UUID) -> None:
        stats = await repo.get_poi_stats(user_id)
        assert stats["total"] == 0
        assert stats["avg_score"] == 0.0
        assert stats["high_priority"] == 0

    async def test_stats_with_data(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            score=60,
            ra=0,
            dec=0,
            source_data={},
        )
        poi2 = await repo.create_poi(
            user_id=user_id,
            source_id="s2",
            rule_id=db_rule.id,
            rule_name="r",
            score=80,
            ra=0,
            dec=0,
            source_data={},
        )
        await repo.update_poi_status(poi2.id, "reviewed")

        stats = await repo.get_poi_stats(user_id)
        assert stats["total"] == 2
        assert stats["by_status"]["new"] == 1
        assert stats["by_status"]["reviewed"] == 1
        assert stats["avg_score"] == 70.0
        assert stats["high_priority"] == 1

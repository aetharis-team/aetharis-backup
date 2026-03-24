"""Tests for POIRepository -- CRUD, batch, filtering, stats, external."""

import uuid
from unittest.mock import patch

import pytest
from sqlalchemy.exc import DataError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.discovery_engine.models import DiscoveryRule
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
    ):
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

    async def test_get_poi(self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID):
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

    async def test_get_poi_not_found(self, repo: POIRepository):
        assert await repo.get_poi(uuid.uuid4()) is None

    async def test_update_status(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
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
        assert updated.status == "reviewed"
        assert updated.notes == "OK"
        assert updated.updated_at is not None

    async def test_update_status_not_found(self, repo: POIRepository):
        assert await repo.update_poi_status(uuid.uuid4(), "reviewed") is False

    async def test_update_interpretation(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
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
        assert updated.interpretation == "Likely white dwarf"

    async def test_update_interpretation_not_found(self, repo: POIRepository):
        assert await repo.update_poi_interpretation(uuid.uuid4(), "x") is False

    async def test_delete_poi(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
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

    async def test_delete_poi_not_found(self, repo: POIRepository):
        assert await repo.delete_poi(uuid.uuid4()) is False


# -- Batch creation ----------------------------------------------------------


class TestBatchCreation:
    """Batch POI creation with deduplication."""

    async def test_batch_create(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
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
    ):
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
    ):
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


# -- Listing and filtering --------------------------------------------------


class TestListAndFilter:
    """POI listing with filters."""

    async def test_list_pois(self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID):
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
    ):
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
    ):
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
    ):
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
    ):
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

    async def test_stats_empty(self, repo: POIRepository, user_id: uuid.UUID):
        stats = await repo.get_poi_stats(user_id)
        assert stats["total"] == 0
        assert stats["avg_score"] == 0.0
        assert stats["high_priority"] == 0

    async def test_stats_with_data(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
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


# -- External POI + matching ------------------------------------------------


class TestExternalPOI:
    """External POI CRUD and matching."""

    async def test_create_external_poi(self, repo: POIRepository, user_id: uuid.UUID):
        epoi = await repo.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:HD 123",
            source="simbad",
            ra=120.0,
            dec=-30.0,
            name="HD 123",
            object_type="Star",
            magnitude=8.5,
        )
        assert epoi.id is not None
        assert epoi.external_id == "SIMBAD:HD 123"

    async def test_batch_create_external(self, repo: POIRepository, user_id: uuid.UUID):
        data = [
            {
                "external_id": f"SIMBAD:X{i}",
                "source": "simbad",
                "ra": 10.0 + i,
                "dec": 20.0,
                "name": f"X{i}",
            }
            for i in range(3)
        ]
        count = await repo.create_external_pois_batch(data, user_id=user_id)
        assert count == 3

    async def test_find_nearby(self, repo: POIRepository, user_id: uuid.UUID):
        await repo.create_external_poi(
            user_id=user_id,
            external_id="NEAR",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="Near",
        )
        await repo.create_external_poi(
            user_id=user_id,
            external_id="FAR",
            source="simbad",
            ra=100.0,
            dec=80.0,
            name="Far",
        )
        nearby = await repo.find_nearby_external(
            user_id=user_id, ra=10.01, dec=20.01, radius_deg=0.1
        )
        assert len(nearby) == 1
        assert nearby[0].external_id == "NEAR"

    async def test_link_match(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={},
        )
        epoi = await repo.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:M1",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="M1",
        )
        match = await repo.link_match(
            poi_id=poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=1.5,
            confidence=0.95,
        )
        assert match.separation_arcsec == 1.5

    async def test_get_matches_for_poi(
        self, repo: POIRepository, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={},
        )
        epoi = await repo.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:M2",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="M2",
        )
        await repo.link_match(
            poi_id=poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=2.0,
            confidence=0.9,
        )
        matches = await repo.get_matches_for_poi(poi.id)
        assert len(matches) == 1
        assert matches[0].external_poi.name == "M2"

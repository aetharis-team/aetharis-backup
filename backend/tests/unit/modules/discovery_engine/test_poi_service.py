"""Tests for POIService -- CRUD, batch, filtering, stats, rules, external."""

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.exc import DataError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.discovery_engine.models import DiscoveryRule
from backend.modules.discovery_engine.poi_service import POIService


@pytest.fixture
async def svc(test_session: AsyncSession) -> POIService:
    """POIService bound to test session."""
    return POIService(test_session)


@pytest.fixture
async def db_rule(test_session: AsyncSession) -> DiscoveryRule:
    """Create a rule in DB for POI FK references."""
    rule = DiscoveryRule(name="test_rule", conditions=[], priority="medium")
    test_session.add(rule)
    await test_session.commit()
    await test_session.refresh(rule)
    return rule


@pytest.fixture
def user_id() -> uuid.UUID:
    return uuid.uuid4()


# -- POI CRUD ---------------------------------------------------------------


class TestPOICrud:
    """Create, read, update, delete POIs."""

    @pytest.mark.anyio
    async def test_create_poi(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
        poi = await svc.create_poi(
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

    @pytest.mark.anyio
    async def test_get_poi(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        fetched = await svc.get_poi(poi.id)
        assert fetched is not None
        assert fetched.source_id == "s1"

    @pytest.mark.anyio
    async def test_get_poi_not_found(self, svc: POIService):
        assert await svc.get_poi(uuid.uuid4()) is None

    @pytest.mark.anyio
    async def test_update_status(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        result = await svc.update_poi_status(poi.id, "reviewed", notes="OK")
        assert result is True
        updated = await svc.get_poi(poi.id)
        assert updated.status == "reviewed"
        assert updated.notes == "OK"
        assert updated.updated_at is not None

    @pytest.mark.anyio
    async def test_update_status_not_found(self, svc: POIService):
        assert await svc.update_poi_status(uuid.uuid4(), "reviewed") is False

    @pytest.mark.anyio
    async def test_update_interpretation(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        result = await svc.update_poi_interpretation(poi.id, "Likely white dwarf")
        assert result is True
        updated = await svc.get_poi(poi.id)
        assert updated.interpretation == "Likely white dwarf"

    @pytest.mark.anyio
    async def test_update_interpretation_not_found(self, svc: POIService):
        assert await svc.update_poi_interpretation(uuid.uuid4(), "x") is False

    @pytest.mark.anyio
    async def test_delete_poi(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        assert await svc.delete_poi(poi.id) is True
        assert await svc.get_poi(poi.id) is None

    @pytest.mark.anyio
    async def test_delete_poi_not_found(self, svc: POIService):
        assert await svc.delete_poi(uuid.uuid4()) is False


# -- Batch creation ----------------------------------------------------------


class TestBatchCreation:
    """Batch POI creation with deduplication."""

    @pytest.mark.anyio
    async def test_batch_create(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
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
        count = await svc.create_pois_batch(data, user_id=user_id)
        assert count == 3

    @pytest.mark.anyio
    async def test_batch_skips_duplicates(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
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
        count1 = await svc.create_pois_batch(data, user_id=user_id)
        assert count1 == 1
        count2 = await svc.create_pois_batch(data, user_id=user_id)
        assert count2 == 0

    @pytest.mark.anyio
    async def test_regression_issue20a_non_integrity_error_continues_batch(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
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
        original_flush = svc._session.flush

        async def patched_flush(*args, **kwargs):
            nonlocal flush_call_count
            flush_call_count += 1
            if flush_call_count == 1:
                raise DataError("simulated data error", params=None, orig=Exception("orig"))
            return await original_flush(*args, **kwargs)

        with patch.object(svc._session, "flush", side_effect=patched_flush):
            count = await svc.create_pois_batch([bad, good], user_id=user_id)

        assert count == 1


# -- Listing and filtering --------------------------------------------------


class TestListAndFilter:
    """POI listing with filters."""

    @pytest.mark.anyio
    async def test_list_pois(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
        for i in range(3):
            await svc.create_poi(
                user_id=user_id,
                source_id=f"s{i}",
                rule_id=db_rule.id,
                rule_name="r",
                score=float(i * 30),
                ra=0,
                dec=0,
                source_data={},
            )
        pois = await svc.list_pois(user_id=user_id)
        assert len(pois) == 3
        # Default order: score desc
        assert pois[0].score >= pois[1].score >= pois[2].score

    @pytest.mark.anyio
    async def test_list_filter_status(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        await svc.update_poi_status(poi.id, "reviewed")
        await svc.create_poi(
            user_id=user_id,
            source_id="s2",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        reviewed = await svc.list_pois(user_id=user_id, status="reviewed")
        assert len(reviewed) == 1

    @pytest.mark.anyio
    async def test_list_filter_min_score(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        await svc.create_poi(
            user_id=user_id,
            source_id="lo",
            rule_id=db_rule.id,
            rule_name="r",
            score=20,
            ra=0,
            dec=0,
            source_data={},
        )
        await svc.create_poi(
            user_id=user_id,
            source_id="hi",
            rule_id=db_rule.id,
            rule_name="r",
            score=80,
            ra=0,
            dec=0,
            source_data={},
        )
        pois = await svc.list_pois(user_id=user_id, min_score=50)
        assert len(pois) == 1
        assert pois[0].source_id == "hi"

    @pytest.mark.anyio
    async def test_list_pagination(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        for i in range(5):
            await svc.create_poi(
                user_id=user_id,
                source_id=f"s{i}",
                rule_id=db_rule.id,
                rule_name="r",
                ra=0,
                dec=0,
                source_data={},
            )
        page1 = await svc.list_pois(user_id=user_id, limit=2, offset=0)
        page2 = await svc.list_pois(user_id=user_id, limit=2, offset=2)
        assert len(page1) == 2
        assert len(page2) == 2

    @pytest.mark.anyio
    async def test_list_other_user_isolated(self, svc: POIService, db_rule: DiscoveryRule):
        user1 = uuid.uuid4()
        user2 = uuid.uuid4()
        await svc.create_poi(
            user_id=user1,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=0,
            dec=0,
            source_data={},
        )
        pois = await svc.list_pois(user_id=user2)
        assert len(pois) == 0


# -- Stats -------------------------------------------------------------------


class TestStats:
    """POI statistics."""

    @pytest.mark.anyio
    async def test_stats_empty(self, svc: POIService, user_id: uuid.UUID):
        stats = await svc.get_poi_stats(user_id)
        assert stats["total"] == 0
        assert stats["avg_score"] == 0.0

    @pytest.mark.anyio
    async def test_stats_with_data(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            score=60,
            ra=0,
            dec=0,
            source_data={},
        )
        poi2 = await svc.create_poi(
            user_id=user_id,
            source_id="s2",
            rule_id=db_rule.id,
            rule_name="r",
            score=80,
            ra=0,
            dec=0,
            source_data={},
        )
        await svc.update_poi_status(poi2.id, "reviewed")

        stats = await svc.get_poi_stats(user_id)
        assert stats["total"] == 2
        assert stats["by_status"]["new"] == 1
        assert stats["by_status"]["reviewed"] == 1
        assert stats["avg_score"] == 70.0


# -- Rules DB CRUD ----------------------------------------------------------


class TestRulesDB:
    """Rules persistence in database."""

    @pytest.mark.anyio
    async def test_save_rule(self, svc: POIService, user_id: uuid.UUID):
        rule = await svc.save_rule(
            user_id=user_id,
            name="custom_1",
            conditions=[{"field": "bp_rp", "operator": ">", "value": 4.5}],
            priority="high",
            tags=["test"],
        )
        assert rule.id is not None
        assert rule.name == "custom_1"

    @pytest.mark.anyio
    async def test_get_rule(self, svc: POIService, user_id: uuid.UUID):
        rule = await svc.save_rule(
            user_id=user_id,
            name="r1",
            conditions=[],
            priority="medium",
        )
        fetched = await svc.get_rule(rule.id)
        assert fetched is not None
        assert fetched.name == "r1"

    @pytest.mark.anyio
    async def test_get_rule_not_found(self, svc: POIService):
        assert await svc.get_rule(uuid.uuid4()) is None

    @pytest.mark.anyio
    async def test_list_rules(self, svc: POIService, user_id: uuid.UUID):
        await svc.save_rule(user_id=user_id, name="r1", conditions=[])
        await svc.save_rule(user_id=user_id, name="r2", conditions=[])
        rules = await svc.list_rules(user_id=user_id)
        assert len(rules) == 2

    @pytest.mark.anyio
    async def test_list_rules_includes_global(self, svc: POIService, user_id: uuid.UUID):
        await svc.save_rule(user_id=None, name="global", conditions=[], is_preset=True)
        await svc.save_rule(user_id=user_id, name="personal", conditions=[])
        rules = await svc.list_rules(user_id=user_id)
        assert len(rules) == 2

    @pytest.mark.anyio
    async def test_toggle_rule(self, svc: POIService, user_id: uuid.UUID):
        rule = await svc.save_rule(user_id=user_id, name="r1", conditions=[])
        new_state = await svc.toggle_rule(rule.id)
        assert new_state is False
        new_state = await svc.toggle_rule(rule.id)
        assert new_state is True

    @pytest.mark.anyio
    async def test_toggle_not_found(self, svc: POIService):
        assert await svc.toggle_rule(uuid.uuid4()) is None

    @pytest.mark.anyio
    async def test_delete_custom_rule(self, svc: POIService, user_id: uuid.UUID):
        rule = await svc.save_rule(user_id=user_id, name="r1", conditions=[])
        assert await svc.delete_rule(rule.id) is True
        assert await svc.get_rule(rule.id) is None

    @pytest.mark.anyio
    async def test_delete_preset_blocked(self, svc: POIService):
        rule = await svc.save_rule(name="preset", conditions=[], is_preset=True)
        assert await svc.delete_rule(rule.id) is False

    @pytest.mark.anyio
    async def test_delete_not_found(self, svc: POIService):
        assert await svc.delete_rule(uuid.uuid4()) is False


# -- External POI + matching ------------------------------------------------


class TestExternalPOI:
    """External POI CRUD and matching."""

    @pytest.mark.anyio
    async def test_create_external_poi(self, svc: POIService, user_id: uuid.UUID):
        epoi = await svc.create_external_poi(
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

    @pytest.mark.anyio
    async def test_batch_create_external(self, svc: POIService, user_id: uuid.UUID):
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
        count = await svc.create_external_pois_batch(data, user_id=user_id)
        assert count == 3

    @pytest.mark.anyio
    async def test_find_nearby(self, svc: POIService, user_id: uuid.UUID):
        await svc.create_external_poi(
            user_id=user_id,
            external_id="NEAR",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="Near",
        )
        await svc.create_external_poi(
            user_id=user_id,
            external_id="FAR",
            source="simbad",
            ra=100.0,
            dec=80.0,
            name="Far",
        )
        nearby = await svc.find_nearby_external(
            user_id=user_id, ra=10.01, dec=20.01, radius_deg=0.1
        )
        assert len(nearby) == 1
        assert nearby[0].external_id == "NEAR"

    @pytest.mark.anyio
    async def test_link_match(self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={},
        )
        epoi = await svc.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:M1",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="M1",
        )
        match = await svc.link_match(
            poi_id=poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=1.5,
            confidence=0.95,
        )
        assert match.separation_arcsec == 1.5

    @pytest.mark.anyio
    async def test_get_matches_for_poi(
        self, svc: POIService, db_rule: DiscoveryRule, user_id: uuid.UUID
    ):
        poi = await svc.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={},
        )
        epoi = await svc.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:M2",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="M2",
        )
        await svc.link_match(
            poi_id=poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=2.0,
            confidence=0.9,
        )
        matches = await svc.get_matches_for_poi(poi.id)
        assert len(matches) == 1
        assert matches[0].external_poi.name == "M2"


# -- Regression: ISSUE-24-D list_rules pagination ----------------------------


class TestRegressionISSUE24D:
    """ISSUE-24-D: list_rules accepts limit/offset params."""

    @pytest.mark.anyio
    async def test_regression_ISSUE24D_list_rules_pagination(
        self, svc: POIService, user_id: uuid.UUID
    ):
        """list_rules must respect limit/offset parameters."""
        for i in range(5):
            await svc.save_rule(user_id=user_id, name=f"rule_{i}", conditions=[])

        page1 = await svc.list_rules(user_id=user_id, limit=2, offset=0)
        page2 = await svc.list_rules(user_id=user_id, limit=2, offset=2)
        all_rules = await svc.list_rules(user_id=user_id, limit=100, offset=0)

        assert len(page1) == 2
        assert len(page2) == 2
        assert len(all_rules) == 5

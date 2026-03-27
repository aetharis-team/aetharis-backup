"""Tests for discovery_engine ORM models -- CRUD, relations, constraints."""

import uuid
from collections.abc import AsyncGenerator, Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from backend.modules.discovery_engine.models import (
    POI,
    DiscoveryRule,
    ExternalPOI,
    POIExternalMatch,
)


@pytest.fixture
async def sample_rule(test_session: AsyncSession) -> DiscoveryRule:
    """Create a sample discovery rule."""
    rule = DiscoveryRule(
        name="test_rule",
        description="A test rule",
        conditions=[{"field": "bp_rp", "operator": ">", "value": 4.5}],
        priority="high",
        tags=["test"],
    )
    test_session.add(rule)
    await test_session.commit()
    await test_session.refresh(rule)
    return rule


@pytest.fixture
async def sample_poi(
    test_session: AsyncSession, sample_rule: DiscoveryRule, make_user: Callable
) -> POI:
    """Create a sample POI."""
    poi = POI(
        user_id=await make_user(),
        source_id="Gaia DR3 12345",
        rule_id=sample_rule.id,
        rule_name="test_rule",
        score=75.5,
        ra=180.0,
        dec=45.0,
        source_data={"phot_g_mean_mag": 14.5, "bp_rp": 5.2},
        anomalies=[{"type": "color", "sigma": 4.2}],
    )
    test_session.add(poi)
    await test_session.commit()
    await test_session.refresh(poi)
    return poi


class TestDiscoveryRuleModel:
    """CRUD operations on DiscoveryRule."""

    async def test_create_rule_auto_uuid(self, test_session: AsyncSession) -> None:
        rule = DiscoveryRule(name="auto_uuid", conditions=[])
        test_session.add(rule)
        await test_session.commit()
        await test_session.refresh(rule)
        assert rule.id is not None
        assert isinstance(rule.id, uuid.UUID)

    async def test_create_rule_auto_timestamp(self, test_session: AsyncSession) -> None:
        rule = DiscoveryRule(name="auto_ts", conditions=[])
        test_session.add(rule)
        await test_session.commit()
        await test_session.refresh(rule)
        assert rule.created_at is not None
        assert rule.updated_at is None

    async def test_read_rule(self, test_session: AsyncSession, sample_rule: DiscoveryRule) -> None:
        result = await test_session.execute(
            select(DiscoveryRule).where(DiscoveryRule.id == sample_rule.id)
        )
        rule = result.scalar_one()
        assert rule.name == "test_rule"
        assert rule.priority == "high"
        assert rule.conditions == [{"field": "bp_rp", "operator": ">", "value": 4.5}]

    async def test_update_rule(
        self, test_session: AsyncSession, sample_rule: DiscoveryRule
    ) -> None:
        sample_rule.description = "Updated description"
        sample_rule.updated_at = datetime.now(UTC)
        await test_session.commit()
        await test_session.refresh(sample_rule)
        assert sample_rule.description == "Updated description"
        assert sample_rule.updated_at is not None

    async def test_json_tags_field(
        self, test_session: AsyncSession, sample_rule: DiscoveryRule
    ) -> None:
        assert sample_rule.tags == ["test"]

    async def test_unique_constraint_same_user_same_name(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        r1 = DiscoveryRule(user_id=user_id, name="dup", conditions=[])
        test_session.add(r1)
        await test_session.commit()

        r2 = DiscoveryRule(user_id=user_id, name="dup", conditions=[])
        test_session.add(r2)
        with pytest.raises(Exception):  # noqa: B017
            await test_session.flush()

    async def test_different_users_same_name_ok(
        self, test_session: AsyncSession, make_user: Callable
    ) -> None:
        for _ in range(2):
            rule = DiscoveryRule(user_id=await make_user(), name="shared_name", conditions=[])
            test_session.add(rule)
        await test_session.commit()

        result = await test_session.execute(
            select(DiscoveryRule).where(DiscoveryRule.name == "shared_name")
        )
        rules = result.scalars().all()
        assert len(rules) == 2
        assert rules[0].user_id != rules[1].user_id

    def test_regression_F375_preset_partial_unique_index_declared(self):
        """F-375: migration 010 partial unique index on preset names must be declared.

        Verifies that the Alembic migration 010 defines the partial unique index
        'uq_de_rule_preset_name' on (name) WHERE user_id IS NULL. The actual DB
        enforcement is PostgreSQL-only; this test verifies the migration script
        contains the expected DDL.
        """
        import importlib

        migration = importlib.import_module(
            "backend.migrations.versions.010_fix_poi_rule_fk_cascade_and_preset_index"
        )
        import inspect

        source = inspect.getsource(migration.upgrade)
        assert "uq_de_rule_preset_name" in source, (
            "Migration 010 must define partial unique index 'uq_de_rule_preset_name'"
        )
        assert "WHERE user_id IS NULL" in source, (
            "Partial index must filter on 'WHERE user_id IS NULL' for preset rules"
        )

    async def test_filter_by_enabled(self, test_session: AsyncSession) -> None:
        test_session.add(DiscoveryRule(name="on", conditions=[], enabled=True))
        test_session.add(DiscoveryRule(name="off", conditions=[], enabled=False))
        await test_session.commit()

        result = await test_session.execute(
            select(DiscoveryRule).where(DiscoveryRule.enabled.is_(True))
        )
        enabled = result.scalars().all()
        assert all(r.enabled for r in enabled)


class TestPOIModel:
    """CRUD operations on POI."""

    async def test_create_poi_auto_uuid(self, test_session: AsyncSession, sample_poi: POI) -> None:
        assert sample_poi.id is not None
        assert isinstance(sample_poi.id, uuid.UUID)

    async def test_create_poi_defaults(
        self, test_session: AsyncSession, sample_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        poi = POI(
            user_id=user_id,
            source_id="Gaia DR3 999",
            rule_id=sample_rule.id,
            rule_name="test_rule",
            ra=0.0,
            dec=0.0,
            source_data={},
        )
        test_session.add(poi)
        await test_session.commit()
        await test_session.refresh(poi)
        assert poi.status == "new"
        assert poi.score == 0.0
        assert poi.anomalies == []

    async def test_read_poi_source_data(self, test_session: AsyncSession, sample_poi: POI) -> None:
        result = await test_session.execute(select(POI).where(POI.id == sample_poi.id))
        poi = result.scalar_one()
        assert poi.source_data["phot_g_mean_mag"] == 14.5
        assert poi.ra == 180.0
        assert poi.dec == 45.0

    async def test_update_poi_status(self, test_session: AsyncSession, sample_poi: POI) -> None:
        sample_poi.status = "reviewed"
        sample_poi.notes = "Interesting candidate"
        sample_poi.updated_at = datetime.now(UTC)
        await test_session.commit()
        await test_session.refresh(sample_poi)
        assert sample_poi.status == "reviewed"
        assert sample_poi.notes == "Interesting candidate"

    async def test_filter_by_status_and_score(
        self, test_session: AsyncSession, sample_rule: DiscoveryRule, user_id: uuid.UUID
    ) -> None:
        for i, (s, sc) in enumerate([("new", 80), ("reviewed", 50), ("new", 30)]):
            poi = POI(
                user_id=user_id,
                source_id=f"src_{i}",
                rule_id=sample_rule.id,
                rule_name="r",
                status=s,
                score=sc,
                ra=0.0,
                dec=0.0,
                source_data={},
            )
            test_session.add(poi)
        await test_session.commit()

        result = await test_session.execute(
            select(POI).where(POI.user_id == user_id, POI.status == "new", POI.score >= 50)
        )
        filtered = result.scalars().all()
        assert len(filtered) == 1
        assert filtered[0].score == 80

    async def test_poi_rule_relationship(self, test_session: AsyncSession, sample_poi: POI) -> None:
        result = await test_session.execute(select(POI).where(POI.id == sample_poi.id))
        poi = result.scalar_one()
        assert poi.rule is not None
        assert poi.rule.name == "test_rule"

    async def test_regression_ISSUE18A_cascade_delete_rule_removes_pois(
        self, test_session: AsyncSession, sample_poi: POI, sample_rule: DiscoveryRule
    ) -> None:
        """ISSUE-18-A: rule_id FK has ondelete=CASCADE; deleting a rule must cascade to POIs.

        Note: SQLite does not enforce FK constraints by default. This test verifies that
        the ORM model declares the correct ondelete value. The actual DB-level cascade is
        enforced by the Alembic migration 010 on PostgreSQL.
        """
        poi_id = sample_poi.id
        result = await test_session.execute(select(POI).where(POI.id == poi_id))
        assert result.scalar_one() is not None

        # Verify the FK ondelete value at the table schema level (PostgreSQL migration 010)
        rule_id_col = POI.__table__.c["rule_id"]
        fk = next(iter(rule_id_col.foreign_keys))
        assert fk.ondelete == "CASCADE"


class TestExternalPOIModel:
    """CRUD operations on ExternalPOI."""

    async def test_create_external_poi(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        epoi = ExternalPOI(
            user_id=user_id,
            external_id="SIMBAD:HD 12345",
            source="simbad",
            object_type="Star",
            ra=120.0,
            dec=-30.0,
            name="HD 12345",
            properties={"spectral_type": "G2V"},
            magnitude=8.5,
        )
        test_session.add(epoi)
        await test_session.commit()
        await test_session.refresh(epoi)
        assert epoi.id is not None
        assert epoi.aliases == []
        assert epoi.properties == {"spectral_type": "G2V"}

    async def test_unique_external_id_per_user(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        e1 = ExternalPOI(
            user_id=user_id,
            external_id="SIMBAD:X",
            source="simbad",
            ra=0,
            dec=0,
            name="X",
        )
        test_session.add(e1)
        await test_session.commit()

        e2 = ExternalPOI(
            user_id=user_id,
            external_id="SIMBAD:X",
            source="simbad",
            ra=1,
            dec=1,
            name="X2",
        )
        test_session.add(e2)
        with pytest.raises(Exception):  # noqa: B017
            await test_session.flush()


class TestPOIExternalMatchModel:
    """CRUD on POIExternalMatch + cascade."""

    async def test_create_match(self, test_session: AsyncSession, sample_poi: POI) -> None:
        epoi = ExternalPOI(
            user_id=sample_poi.user_id,
            external_id="SIMBAD:MATCH",
            source="simbad",
            ra=180.0,
            dec=45.0,
            name="Match Star",
        )
        test_session.add(epoi)
        await test_session.commit()

        match = POIExternalMatch(
            poi_id=sample_poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=1.5,
            confidence=0.95,
        )
        test_session.add(match)
        await test_session.commit()
        await test_session.refresh(match)
        assert match.separation_arcsec == 1.5
        assert match.confidence == 0.95

    async def test_unique_poi_external_match(
        self, test_session: AsyncSession, sample_poi: POI
    ) -> None:
        epoi = ExternalPOI(
            user_id=sample_poi.user_id,
            external_id="SIMBAD:UNQ",
            source="simbad",
            ra=0,
            dec=0,
            name="Uniq",
        )
        test_session.add(epoi)
        await test_session.commit()

        m1 = POIExternalMatch(
            poi_id=sample_poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=1.0,
            confidence=0.9,
        )
        test_session.add(m1)
        await test_session.commit()

        m2 = POIExternalMatch(
            poi_id=sample_poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=2.0,
            confidence=0.8,
        )
        test_session.add(m2)
        with pytest.raises(Exception):  # noqa: B017
            await test_session.flush()

    async def test_cascade_delete_poi_removes_matches(
        self, test_session: AsyncSession, sample_poi: POI
    ) -> None:
        epoi = ExternalPOI(
            user_id=sample_poi.user_id,
            external_id="SIMBAD:CASC",
            source="simbad",
            ra=0,
            dec=0,
            name="Casc",
        )
        test_session.add(epoi)
        await test_session.commit()

        match = POIExternalMatch(
            poi_id=sample_poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=1.0,
            confidence=0.9,
        )
        test_session.add(match)
        await test_session.commit()
        match_id = match.id

        # Reload POI so ORM cascade sees the children
        await test_session.refresh(sample_poi, attribute_names=["external_matches"])
        await test_session.delete(sample_poi)
        await test_session.commit()

        test_session.expire_all()
        result = await test_session.execute(
            select(POIExternalMatch).where(POIExternalMatch.id == match_id)
        )
        assert result.scalar_one_or_none() is None

    async def test_poi_external_matches_relationship(
        self, test_session: AsyncSession, sample_poi: POI
    ) -> None:
        epoi = ExternalPOI(
            user_id=sample_poi.user_id,
            external_id="SIMBAD:REL",
            source="simbad",
            ra=0,
            dec=0,
            name="Rel",
        )
        test_session.add(epoi)
        await test_session.commit()

        match = POIExternalMatch(
            poi_id=sample_poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=2.5,
            confidence=0.7,
        )
        test_session.add(match)
        await test_session.commit()
        await test_session.refresh(sample_poi)

        assert len(sample_poi.external_matches) == 1
        assert sample_poi.external_matches[0].external_poi.name == "Rel"


class TestRegressionIssue18LazyLoading:
    """Regression tests for ISSUE-18-D and ISSUE-18-E: lazy loading relationships."""

    async def test_regression_ISSUE18D_pois_relationship_is_select_not_selectin(self):
        """ISSUE-18-D: DiscoveryRule.pois must not use selectin (causes N+1 on list_rules)."""
        from sqlalchemy import inspect as sa_inspect

        mapper = sa_inspect(DiscoveryRule)
        rel = mapper.relationships["pois"]
        assert rel.lazy == "select", (
            f"DiscoveryRule.pois lazy strategy is '{rel.lazy}', expected 'select'. "
            "selectin would eagerly load all POIs on every list_rules call."
        )

    async def test_regression_ISSUE18E_poi_rule_relationship_is_select_not_selectin(self):
        """ISSUE-18-E: POI.rule must not use selectin to avoid circular selectin with DiscoveryRule.pois."""
        from sqlalchemy import inspect as sa_inspect

        mapper = sa_inspect(POI)
        rel = mapper.relationships["rule"]
        assert rel.lazy == "select", (
            f"POI.rule lazy strategy is '{rel.lazy}', expected 'select'. "
            "selectin on both sides creates a circular loading loop."
        )


@pytest.fixture
async def session_with_preset_index(
    test_engine: AsyncEngine, _truncate_tables: None
) -> AsyncGenerator[AsyncSession, None]:
    """Session backed by an engine that has the migration 010 partial unique index.

    Base.metadata.create_all does not run Alembic migrations, so the partial index
    'uq_de_rule_preset_name' (PostgreSQL-only, WHERE user_id IS NULL) is absent from
    the normal test schema. This fixture creates it manually before yielding the session
    and drops it on teardown to avoid side effects on other tests.
    """
    from sqlalchemy.ext.asyncio import async_sessionmaker

    async with test_engine.begin() as conn:
        await conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_de_rule_preset_name "
                "ON de_discovery_rules (name) WHERE user_id IS NULL"
            )
        )

    maker = async_sessionmaker(test_engine, expire_on_commit=False)
    async with maker() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.execute(text("DROP INDEX IF EXISTS uq_de_rule_preset_name"))


class TestRegressionMigration010PartialIndex:
    """GH-196: migration 010 partial unique index on preset rule names.

    The partial index uq_de_rule_preset_name is PostgreSQL-only and is created
    by migration 010 (not by Base.metadata.create_all). The fixture
    session_with_preset_index creates it manually so these tests exercise the
    real DB constraint without depending on Alembic being run in the test suite.
    """

    async def test_two_preset_rules_same_name_rejected(
        self, session_with_preset_index: AsyncSession
    ) -> None:
        """Two preset rules (user_id IS NULL) with the same name violate the partial index."""
        r1 = DiscoveryRule(user_id=None, name="duplicate_preset", conditions=[])
        session_with_preset_index.add(r1)
        await session_with_preset_index.commit()

        r2 = DiscoveryRule(user_id=None, name="duplicate_preset", conditions=[])
        session_with_preset_index.add(r2)
        with pytest.raises(IntegrityError):
            await session_with_preset_index.flush()

    async def test_two_user_rules_same_name_allowed(
        self, session_with_preset_index: AsyncSession, make_user: Callable
    ) -> None:
        """Two user rules (user_id IS NOT NULL) with the same name are allowed by the partial index."""
        uid1 = await make_user()
        uid2 = await make_user()
        r1 = DiscoveryRule(user_id=uid1, name="shared_user_rule", conditions=[])
        r2 = DiscoveryRule(user_id=uid2, name="shared_user_rule", conditions=[])
        session_with_preset_index.add(r1)
        session_with_preset_index.add(r2)
        await session_with_preset_index.commit()

        result = await session_with_preset_index.execute(
            select(DiscoveryRule).where(DiscoveryRule.name == "shared_user_rule")
        )
        rules = result.scalars().all()
        assert len(rules) == 2

    async def test_preset_and_user_rule_same_name_coexist(
        self, session_with_preset_index: AsyncSession, make_user: Callable
    ) -> None:
        """A preset rule and a user rule with the same name coexist (index only covers presets)."""
        uid = await make_user()
        preset = DiscoveryRule(user_id=None, name="coexist_rule", conditions=[])
        user_rule = DiscoveryRule(user_id=uid, name="coexist_rule", conditions=[])
        session_with_preset_index.add(preset)
        session_with_preset_index.add(user_rule)
        await session_with_preset_index.commit()

        result = await session_with_preset_index.execute(
            select(DiscoveryRule).where(DiscoveryRule.name == "coexist_rule")
        )
        rules = result.scalars().all()
        assert len(rules) == 2
        user_ids = {r.user_id for r in rules}
        assert None in user_ids
        assert uid in user_ids

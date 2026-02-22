"""Tests for discovery_engine database schema -- tables, FK, constraints."""

import uuid

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

import backend.modules.discovery_engine.models as _  # noqa: F401  register tables


@pytest.fixture
async def inspector(test_engine: AsyncEngine):
    """Return a SQLAlchemy inspector bound to the test engine."""
    async with test_engine.connect() as conn:
        insp = await conn.run_sync(lambda sync_conn: inspect(sync_conn))
        yield insp


class TestDiscoveryRulesTable:
    """de_discovery_rules table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "de_discovery_rules" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {
                    c["name"] for c in inspect(sync_conn).get_columns("de_discovery_rules")
                }
            )
        expected = {
            "id",
            "user_id",
            "name",
            "description",
            "conditions",
            "priority",
            "enabled",
            "is_preset",
            "tags",
            "created_at",
            "updated_at",
        }
        assert expected.issubset(cols)

    @pytest.mark.anyio
    async def test_default_enabled_true(self, test_session: AsyncSession):
        from backend.modules.discovery_engine.models import DiscoveryRule

        rule = DiscoveryRule(
            name="test_rule",
            conditions=[{"field": "bp_rp", "operator": ">", "value": 4.5}],
        )
        test_session.add(rule)
        await test_session.commit()
        await test_session.refresh(rule)
        assert rule.enabled is True
        assert rule.is_preset is False

    @pytest.mark.anyio
    async def test_user_id_nullable_for_presets(self, test_session: AsyncSession):
        from backend.modules.discovery_engine.models import DiscoveryRule

        rule = DiscoveryRule(
            user_id=None,
            name="preset_rule",
            conditions=[],
            is_preset=True,
        )
        test_session.add(rule)
        await test_session.commit()
        await test_session.refresh(rule)
        assert rule.user_id is None


class TestPOIsTable:
    """de_pois table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "de_pois" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {c["name"] for c in inspect(sync_conn).get_columns("de_pois")}
            )
        expected = {
            "id",
            "user_id",
            "source_id",
            "rule_id",
            "rule_name",
            "status",
            "score",
            "ra",
            "dec",
            "source_data",
            "anomalies",
            "interpretation",
            "notes",
            "region",
            "created_at",
            "updated_at",
        }
        assert expected.issubset(cols)

    @pytest.mark.anyio
    async def test_default_status_new(self, test_session: AsyncSession):
        from backend.modules.discovery_engine.models import POI, DiscoveryRule

        rule = DiscoveryRule(name="r", conditions=[])
        test_session.add(rule)
        await test_session.commit()

        poi = POI(
            user_id=uuid.uuid4(),
            source_id="Gaia DR3 123",
            rule_id=rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={"phot_g_mean_mag": 14.5},
        )
        test_session.add(poi)
        await test_session.commit()
        await test_session.refresh(poi)
        assert poi.status == "new"
        assert poi.score == 0.0


class TestExternalPOIsTable:
    """de_external_pois table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "de_external_pois" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {
                    c["name"] for c in inspect(sync_conn).get_columns("de_external_pois")
                }
            )
        expected = {
            "id",
            "user_id",
            "external_id",
            "source",
            "object_type",
            "ra",
            "dec",
            "name",
            "aliases",
            "properties",
            "magnitude",
            "variability_type",
            "discovery_date",
            "created_at",
            "updated_at",
        }
        assert expected.issubset(cols)


class TestPOIExternalMatchesTable:
    """de_poi_external_matches table structure."""

    @pytest.mark.anyio
    async def test_table_exists(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            tables = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
        assert "de_poi_external_matches" in tables

    @pytest.mark.anyio
    async def test_columns(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            cols = await conn.run_sync(
                lambda sync_conn: {
                    c["name"] for c in inspect(sync_conn).get_columns("de_poi_external_matches")
                }
            )
        expected = {
            "id",
            "poi_id",
            "external_poi_id",
            "separation_arcsec",
            "confidence",
            "created_at",
        }
        assert expected.issubset(cols)


class TestForeignKeys:
    """FK constraints."""

    @pytest.mark.anyio
    async def test_rules_fk_user(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("de_discovery_rules")
            )
        user_fks = [fk for fk in fks if fk["referred_table"] == "users"]
        assert len(user_fks) == 1

    @pytest.mark.anyio
    async def test_pois_fk_user(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("de_pois")
            )
        user_fks = [fk for fk in fks if fk["referred_table"] == "users"]
        assert len(user_fks) == 1

    @pytest.mark.anyio
    async def test_pois_fk_rule(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("de_pois")
            )
        rule_fks = [fk for fk in fks if fk["referred_table"] == "de_discovery_rules"]
        assert len(rule_fks) == 1

    @pytest.mark.anyio
    async def test_matches_fk_poi(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("de_poi_external_matches")
            )
        poi_fks = [fk for fk in fks if fk["referred_table"] == "de_pois"]
        assert len(poi_fks) == 1

    @pytest.mark.anyio
    async def test_matches_fk_external_poi(self, test_engine: AsyncEngine):
        async with test_engine.connect() as conn:
            fks = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_foreign_keys("de_poi_external_matches")
            )
        ext_fks = [fk for fk in fks if fk["referred_table"] == "de_external_pois"]
        assert len(ext_fks) == 1

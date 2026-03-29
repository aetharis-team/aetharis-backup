"""Tests for SatelliteSyncService."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import AsyncSession

from backend.shared.cache import RedisCache
from backend.shared.data_sources.health import HEALTH_CACHE_SOURCE
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.data_sources.sync_service import (
    SYNC_METADATA_SOURCE,
    SatelliteSyncService,
    _map_spacetrack_categories,
)
from backend.tests.factories.astronomical import SatelliteFactory, SpaceObjectFactory


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="test")


@pytest.fixture
def sync_service(test_session: AsyncSession, cache: RedisCache) -> SatelliteSyncService:
    return SatelliteSyncService(test_session, cache)


@pytest.fixture
def satellite_repo(test_session: AsyncSession) -> SatelliteRepository:
    return SatelliteRepository(test_session)


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("backend.shared.data_sources.sync_service.asyncio.sleep", AsyncMock())


class TestSyncSpaceTrack:
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_success(
        self,
        mock_st_cls,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
    ) -> None:
        objects = SpaceObjectFactory.create_batch(5)
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = objects
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        result = await sync_service.sync_spacetrack()

        assert result.source == "spacetrack"
        assert result.records_synced == 5
        assert result.errors is None
        count = await satellite_repo.count()
        assert count == 5

    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_empty_result(self, mock_st_cls, sync_service: SatelliteSyncService) -> None:
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = []
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        result = await sync_service.sync_spacetrack()

        assert result.records_synced == 0
        assert result.errors is None

    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_failure_isolated(self, mock_st_cls, sync_service: SatelliteSyncService) -> None:
        mock_st_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("auth failed"))

        result = await sync_service.sync_spacetrack()

        assert result.records_synced == 0
        assert result.errors is not None
        assert "auth failed" in result.errors[0]


class TestSyncCelesTrak:
    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_success_all_categories(
        self,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
    ):
        call_idx = [0]

        async def _fetch(cache, category, **kwargs):
            idx = call_idx[0]
            call_idx[0] += 1
            return [SatelliteFactory(norad_id=10000 + idx * 10 + i) for i in range(2)]

        mock_fetch.side_effect = _fetch

        result = await sync_service.sync_celestrak()

        assert result.source == "celestrak"
        assert result.records_synced == 26  # 13 categories x 2
        assert result.errors is None

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_partial_category_failure(self, mock_fetch, sync_service: SatelliteSyncService):
        call_idx = [0]

        async def _fetch(cache, category, **kwargs):
            idx = call_idx[0]
            call_idx[0] += 1
            if category == "starlink":
                raise Exception("CelesTrak timeout")
            return [SatelliteFactory(norad_id=50000 + idx * 10)]

        mock_fetch.side_effect = _fetch

        result = await sync_service.sync_celestrak()

        # 12 of 13 categories succeed (1 sat each)
        assert result.records_synced == 12
        assert result.errors is not None
        assert len(result.errors) == 1
        assert "starlink" in result.errors[0]

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_limit_matches_bootstrap(
        self,
        mock_fetch,
        sync_service: SatelliteSyncService,
    ) -> None:
        """Regression #474: sync must use limit=10_000, not 200."""
        mock_fetch.return_value = []

        await sync_service.sync_celestrak()

        for call in mock_fetch.call_args_list:
            assert call.kwargs["limit"] == 10_000, (
                f"sync_celestrak must use limit=10_000 to avoid truncating "
                f"large constellations (Starlink ~6000+), got {call.kwargs['limit']}"
            )

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_satellite_in_two_categories_gets_both(
        self,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ):
        """#478: ISS appears in 'stations' and 'active' -> categories = both."""
        iss = SatelliteFactory(norad_id=25544, name="ISS (ZARYA)")

        async def _fetch(cache, category, **kwargs):
            if category in ("stations", "active"):
                return [iss]
            return []

        mock_fetch.side_effect = _fetch

        result = await sync_service.sync_celestrak()

        assert result.errors is None
        # Expire identity map so ORM re-reads from DB after raw SQL purge
        test_session.expire_all()
        found = await satellite_repo.get_by_norad_ids([25544])
        assert len(found) == 1
        assert sorted(found[0].categories) == ["active", "stations"]

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_satellite_leaving_category_loses_tag(
        self,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ):
        """#478 principal acceptance criterion: satellite that leaves a category loses its tag."""
        iss = SatelliteFactory(norad_id=25544, name="ISS (ZARYA)")

        # First sync: ISS is in stations + active
        async def _fetch_round1(cache, category, **kwargs):
            if category in ("stations", "active"):
                return [iss]
            return []

        mock_fetch.side_effect = _fetch_round1
        await sync_service.sync_celestrak()

        test_session.expire_all()
        found = await satellite_repo.get_by_norad_ids([25544])
        assert sorted(found[0].categories) == ["active", "stations"]

        # Second sync: ISS only in stations (removed from active)
        async def _fetch_round2(cache, category, **kwargs):
            if category == "stations":
                return [iss]
            return []

        mock_fetch.side_effect = _fetch_round2
        await sync_service.sync_celestrak()

        test_session.expire_all()
        found = await satellite_repo.get_by_norad_ids([25544])
        assert found[0].categories == ["stations"]

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_failed_category_not_purged(
        self,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ):
        """#478: when a category fetch fails, its tags must NOT be purged."""
        iss = SatelliteFactory(norad_id=25544, name="ISS (ZARYA)")

        # First sync: ISS in stations + active
        async def _fetch_round1(cache, category, **kwargs):
            if category in ("stations", "active"):
                return [iss]
            return []

        mock_fetch.side_effect = _fetch_round1
        await sync_service.sync_celestrak()

        # Second sync: "active" fetch fails -> ISS must keep "active"
        async def _fetch_round2(cache, category, **kwargs):
            if category == "active":
                raise Exception("CelesTrak timeout")
            if category == "stations":
                return [iss]
            return []

        mock_fetch.side_effect = _fetch_round2
        result = await sync_service.sync_celestrak()

        assert result.errors is not None
        assert any("active" in e for e in result.errors)

        test_session.expire_all()
        found = await satellite_repo.get_by_norad_ids([25544])
        assert sorted(found[0].categories) == ["active", "stations"]

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_spacetrack_tag_preserved_after_celestrak_purge(
        self,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ):
        """#478: 'spacetrack' category is never purged by CelesTrak sync."""
        from backend.shared.data_sources.models import SatelliteCatalog

        # Pre-seed ISS with spacetrack + active via direct upsert
        iss_model = SatelliteCatalog(
            norad_id=25544,
            object_name="ISS (ZARYA)",
            object_id="1998-067A",
            epoch=datetime(2026, 3, 20, 12, 0, 0, tzinfo=UTC),
            omm_fields={"OBJECT_NAME": "ISS", "OBJECT_TYPE": "PAYLOAD"},
            source="spacetrack",
            categories=["spacetrack", "active"],
            object_type="PAYLOAD",
        )
        await satellite_repo.upsert_batch([iss_model])
        await test_session.commit()

        # CelesTrak sync: ISS only in stations (not active)
        # Use a newer epoch so the upsert ON CONFLICT WHERE clause accepts the update
        iss_sat = SatelliteFactory(
            norad_id=25544,
            name="ISS (ZARYA)",
            epoch=datetime(2026, 3, 21, 12, 0, 0, tzinfo=UTC),
        )

        async def _fetch(cache, category, **kwargs):
            if category == "stations":
                return [iss_sat]
            return []

        mock_fetch.side_effect = _fetch
        await sync_service.sync_celestrak()

        test_session.expire_all()
        found = await satellite_repo.get_by_norad_ids([25544])
        cats = sorted(found[0].categories)
        # "spacetrack" was never fetched by CelesTrak -> never purged
        assert "spacetrack" in cats
        # "stations" was upserted via UNION DISTINCT
        assert "stations" in cats
        # "active" was purged because CelesTrak fetched it successfully (empty) and ISS wasn't in it
        assert "active" not in cats


class TestSyncAll:
    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_full_sync(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
    ):
        # SpaceTrack: 3 objects
        st_objects = SpaceObjectFactory.create_batch(3)
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = st_objects
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        # CelesTrak: 1 per category with unique IDs
        idx = [0]

        async def _fetch(cache, category, **kwargs):
            i = idx[0]
            idx[0] += 1
            return [SatelliteFactory(norad_id=60000 + i)]

        mock_fetch.side_effect = _fetch

        total, errors = await sync_service.sync_all()

        assert total == 16  # 3 SpaceTrack + 13 CelesTrak
        assert errors == []
        count = await satellite_repo.count()
        assert count == 16

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_spacetrack_failure_celestrak_continues(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
    ):
        # SpaceTrack fails
        mock_st_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("SpaceTrack down"))

        # CelesTrak succeeds
        idx = [0]

        async def _fetch(cache, category, **kwargs):
            i = idx[0]
            idx[0] += 1
            return [SatelliteFactory(norad_id=70000 + i)]

        mock_fetch.side_effect = _fetch

        total, errors = await sync_service.sync_all()

        assert total == 13  # only CelesTrak
        assert len(errors) == 1
        assert "SpaceTrack" in errors[0]


class TestEpochDedup:
    """Verify that upsert only updates when new epoch > existing."""

    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_newer_epoch_updates(
        self,
        mock_st_cls,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ) -> None:
        old_epoch = datetime(2024, 1, 1, tzinfo=UTC)
        new_epoch = datetime(2024, 6, 1, tzinfo=UTC)

        # Insert with old epoch via SpaceTrack
        old_obj = SpaceObjectFactory(norad_id=99999, epoch=old_epoch, name="OLD-NAME")
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = [old_obj]
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        await sync_service.sync_spacetrack()

        # Now insert with newer epoch
        new_obj = SpaceObjectFactory(norad_id=99999, epoch=new_epoch, name="NEW-NAME")
        mock_client.fetch_comprehensive_catalog.return_value = [new_obj]

        await sync_service.sync_spacetrack()

        rows = await satellite_repo.get_by_norad_ids([99999])
        assert len(rows) == 1
        assert rows[0].object_name == "NEW-NAME"
        assert rows[0].epoch == new_epoch

    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_older_epoch_does_not_update(
        self,
        mock_st_cls,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ) -> None:
        new_epoch = datetime(2024, 6, 1, tzinfo=UTC)
        old_epoch = datetime(2024, 1, 1, tzinfo=UTC)

        # Insert with new epoch first
        new_obj = SpaceObjectFactory(norad_id=88888, epoch=new_epoch, name="FRESH")
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = [new_obj]
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        await sync_service.sync_spacetrack()

        # Try to insert with older epoch
        old_obj = SpaceObjectFactory(norad_id=88888, epoch=old_epoch, name="STALE")
        mock_client.fetch_comprehensive_catalog.return_value = [old_obj]

        await sync_service.sync_spacetrack()

        rows = await satellite_repo.get_by_norad_ids([88888])
        assert len(rows) == 1
        assert rows[0].object_name == "FRESH"  # not overwritten
        assert rows[0].epoch == new_epoch

    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_null_epoch_existing_gets_updated(
        self,
        mock_st_cls,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
        test_session: AsyncSession,
    ) -> None:
        # Insert with no epoch
        obj_no_epoch = SpaceObjectFactory(norad_id=77777, epoch=None, name="NO-EPOCH")
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = [obj_no_epoch]
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        await sync_service.sync_spacetrack()

        # Update with epoch -- should replace
        obj_with_epoch = SpaceObjectFactory(
            norad_id=77777, epoch=datetime(2024, 3, 1, tzinfo=UTC), name="HAS-EPOCH"
        )
        mock_client.fetch_comprehensive_catalog.return_value = [obj_with_epoch]

        await sync_service.sync_spacetrack()

        rows = await satellite_repo.get_by_norad_ids([77777])
        assert len(rows) == 1
        assert rows[0].object_name == "HAS-EPOCH"


class TestCacheInvalidation:
    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_caches_invalidated_after_sync(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        # Populate cache with stale data
        await cache.set("celestrak", "stations", {"stale": True}, ttl=3600)
        await cache.set("spacetrack", "comprehensive_catalog", {"stale": True}, ttl=3600)

        # Setup mocks for sync
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = []
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = []

        await sync_service.sync_all()

        # Caches should be invalidated
        ct_val = await cache.get("celestrak", "stations")
        st_val = await cache.get("spacetrack", "comprehensive_catalog")
        assert ct_val is None
        assert st_val is None


class TestPrecomputerIntegration:
    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_precomputer_called_after_sync(
        self,
        mock_st_cls,
        mock_fetch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = []
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = []

        mock_precomputer = AsyncMock()
        mock_precomputer.precompute_all.return_value = []

        svc = SatelliteSyncService(test_session, cache, precomputer=mock_precomputer)
        await svc.sync_all()

        mock_precomputer.precompute_all.assert_called_once()

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_precomputer_errors_in_sync_errors(
        self,
        mock_st_cls,
        mock_fetch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = []
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = []

        mock_precomputer = AsyncMock()
        mock_precomputer.precompute_all.return_value = ["CZML precompute [stations] failed: boom"]

        svc = SatelliteSyncService(test_session, cache, precomputer=mock_precomputer)
        _total, errors = await svc.sync_all()

        assert any("CZML precompute" in e for e in errors)

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_no_precomputer_skips(
        self,
        mock_st_cls,
        mock_fetch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = []
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = []

        svc = SatelliteSyncService(test_session, cache)  # no precomputer
        _total, errors = await svc.sync_all()

        assert errors == []


class TestCircuitBreakerSkip:
    """#516: sync_all skips sources whose circuit breaker is open."""

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_spacetrack_cb_open_skips_spacetrack(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """When SpaceTrack CB is open, skip it entirely but CelesTrak continues."""
        # Set SpaceTrack circuit breaker to unhealthy
        await cache.set(
            HEALTH_CACHE_SOURCE, "spacetrack", {"healthy": False, "error": "auth"}, ttl=300
        )

        # CelesTrak returns data
        idx = [0]

        async def _fetch(c, category, **kwargs):
            i = idx[0]
            idx[0] += 1
            return [SatelliteFactory(norad_id=80000 + i)]

        mock_fetch.side_effect = _fetch

        total, errors = await sync_service.sync_all()

        # SpaceTrack was skipped
        assert any("SpaceTrack skipped" in e for e in errors)
        # SpaceTrackClient was never instantiated
        mock_st_cls.assert_not_called()
        # CelesTrak still ran
        assert total == 13

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_celestrak_cb_open_skips_celestrak(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """When CelesTrak CB is open, skip it entirely but SpaceTrack continues."""
        # Set CelesTrak circuit breaker to unhealthy
        await cache.set(
            HEALTH_CACHE_SOURCE, "celestrak", {"healthy": False, "error": "timeout"}, ttl=300
        )

        # SpaceTrack returns data
        st_objects = SpaceObjectFactory.create_batch(5)
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = st_objects
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        total, errors = await sync_service.sync_all()

        # CelesTrak was skipped
        assert any("CelesTrak skipped" in e for e in errors)
        # fetch_celestrak was never called
        mock_fetch.assert_not_called()
        # SpaceTrack still ran
        assert total == 5

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_both_cb_open_returns_zero(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """When both CBs are open, total=0 and both sources are skipped."""
        await cache.set(HEALTH_CACHE_SOURCE, "spacetrack", {"healthy": False}, ttl=300)
        await cache.set(HEALTH_CACHE_SOURCE, "celestrak", {"healthy": False}, ttl=300)

        total, errors = await sync_service.sync_all()

        assert total == 0
        assert any("SpaceTrack skipped" in e for e in errors)
        assert any("CelesTrak skipped" in e for e in errors)
        mock_st_cls.assert_not_called()
        mock_fetch.assert_not_called()

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_healthy_cb_does_not_skip(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """Healthy circuit breaker should NOT skip the source."""
        await cache.set(HEALTH_CACHE_SOURCE, "spacetrack", {"healthy": True}, ttl=300)
        await cache.set(HEALTH_CACHE_SOURCE, "celestrak", {"healthy": True}, ttl=300)

        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = SpaceObjectFactory.create_batch(2)
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = [SatelliteFactory(norad_id=90000)]

        total, errors = await sync_service.sync_all()

        # Both sources should have been called
        assert total > 0
        assert not any("skipped" in e for e in errors)

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_no_health_key_does_not_skip(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
    ) -> None:
        """If no health data exists in Redis, sources should not be skipped."""
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = SpaceObjectFactory.create_batch(3)
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = [SatelliteFactory(norad_id=91000)]

        total, errors = await sync_service.sync_all()

        assert total > 0
        assert not any("skipped" in e for e in errors)


class TestSyncMetadata:
    """#534: sync_all writes last-sync timestamps to Redis for provenance."""

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_writes_metadata_after_successful_sync(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """After a successful sync, metadata keys must exist in Redis."""
        st_objects = SpaceObjectFactory.create_batch(3)
        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = st_objects
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        idx = [0]

        async def _fetch(c, category, **kwargs):
            i = idx[0]
            idx[0] += 1
            return [SatelliteFactory(norad_id=95000 + i)]

        mock_fetch.side_effect = _fetch

        await sync_service.sync_all()

        ct_meta = await cache.get(SYNC_METADATA_SOURCE, "last_sync:celestrak")
        assert ct_meta is not None
        assert ct_meta["source"] == "celestrak"
        assert ct_meta["record_count"] == 13
        assert "timestamp" in ct_meta

        st_meta = await cache.get(SYNC_METADATA_SOURCE, "last_sync:spacetrack")
        assert st_meta is not None
        assert st_meta["source"] == "spacetrack"
        assert st_meta["record_count"] == 3
        assert "timestamp" in st_meta

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_skipped_source_does_not_write_metadata(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """When a source is skipped (CB open), no metadata is written for it."""
        # Open SpaceTrack circuit breaker
        await cache.set(HEALTH_CACHE_SOURCE, "spacetrack", {"healthy": False}, ttl=300)

        idx = [0]

        async def _fetch(c, category, **kwargs):
            i = idx[0]
            idx[0] += 1
            return [SatelliteFactory(norad_id=96000 + i)]

        mock_fetch.side_effect = _fetch

        await sync_service.sync_all()

        # SpaceTrack was skipped -> no metadata
        st_meta = await cache.get(SYNC_METADATA_SOURCE, "last_sync:spacetrack")
        assert st_meta is None

        # CelesTrak succeeded -> metadata written
        ct_meta = await cache.get(SYNC_METADATA_SOURCE, "last_sync:celestrak")
        assert ct_meta is not None
        assert ct_meta["record_count"] == 13

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_metadata_timestamp_is_iso_format(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        cache: RedisCache,
    ) -> None:
        """Metadata timestamp must be a parseable ISO 8601 string."""
        from datetime import datetime as dt

        mock_client = AsyncMock()
        mock_client.fetch_comprehensive_catalog.return_value = SpaceObjectFactory.create_batch(1)
        mock_st_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_st_cls.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_fetch.return_value = [SatelliteFactory(norad_id=97000)]

        await sync_service.sync_all()

        ct_meta = await cache.get(SYNC_METADATA_SOURCE, "last_sync:celestrak")
        assert ct_meta is not None
        parsed = dt.fromisoformat(ct_meta["timestamp"])
        assert parsed.tzinfo is not None  # must be timezone-aware


class TestMapSpacetrackCategories:
    """#531 : tests unitaires pour _map_spacetrack_categories."""

    def test_payload_maps_to_active(self) -> None:
        obj = SpaceObjectFactory(name="GENERIC-SAT", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "active"]

    def test_debris_maps_to_debris(self) -> None:
        obj = SpaceObjectFactory(name="DEB-1234", object_type="DEBRIS")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "debris"]

    def test_starlink_payload_maps_to_starlink_and_active(self) -> None:
        obj = SpaceObjectFactory(name="STARLINK-1484", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "starlink", "active"]

    def test_iss_zarya_payload_maps_to_stations_and_active(self) -> None:
        obj = SpaceObjectFactory(name="ISS (ZARYA)", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "stations", "active"]

    def test_oneweb_payload_maps_to_oneweb_and_active(self) -> None:
        obj = SpaceObjectFactory(name="ONEWEB-0012", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "oneweb", "active"]

    def test_tiangong_payload_maps_to_stations_and_active(self) -> None:
        obj = SpaceObjectFactory(name="TIANGONG", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "stations", "active"]

    def test_rocket_body_maps_to_spacetrack_only(self) -> None:
        obj = SpaceObjectFactory(name="FALCON-9-R-B", object_type="ROCKET BODY")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack"]

    def test_unknown_type_maps_to_spacetrack_only(self) -> None:
        obj = SpaceObjectFactory(name="UNKNOWN-OBJ", object_type="UNKNOWN")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack"]

    def test_css_station_maps_to_stations(self) -> None:
        """CSS ( pattern doit matcher la station spatiale chinoise."""
        obj = SpaceObjectFactory(name="CSS (TIANHE)", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "stations", "active"]

    def test_zarya_standalone_maps_to_stations(self) -> None:
        obj = SpaceObjectFactory(name="ZARYA", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert result == ["spacetrack", "stations", "active"]

    def test_spacetrack_always_present(self) -> None:
        """La source 'spacetrack' doit toujours être dans les catégories."""
        for obj_type in ("PAYLOAD", "DEBRIS", "ROCKET BODY", "UNKNOWN"):
            obj = SpaceObjectFactory(name="ANY-OBJ", object_type=obj_type)
            result = _map_spacetrack_categories(obj)
            assert "spacetrack" in result, f"'spacetrack' absent pour object_type={obj_type}"

    def test_mission_extension_vehicle_not_station(self) -> None:
        """Régression #531 : 'MISSION' contient 'ISS' en sous-chaîne."""
        obj = SpaceObjectFactory(name="MISSION EXTENSION VEHICLE 1", object_type="PAYLOAD")
        result = _map_spacetrack_categories(obj)
        assert "stations" not in result
        assert result == ["spacetrack", "active"]

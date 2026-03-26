"""Tests for SatelliteSyncService."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import AsyncSession

from backend.shared.cache import RedisCache
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.shared.data_sources.sync_service import SatelliteSyncService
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
    ) -> None:
        call_idx = [0]

        async def _fetch(cache, category, **kwargs):
            idx = call_idx[0]
            call_idx[0] += 1
            return [SatelliteFactory(norad_id=10000 + idx * 10 + i) for i in range(2)]

        mock_fetch.side_effect = _fetch

        result = await sync_service.sync_celestrak()

        assert result.source == "celestrak"
        assert result.records_synced == 20  # 10 categories x 2
        assert result.errors is None

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    async def test_partial_category_failure(
        self, mock_fetch, sync_service: SatelliteSyncService
    ) -> None:
        call_idx = [0]

        async def _fetch(cache, category, **kwargs):
            idx = call_idx[0]
            call_idx[0] += 1
            if category == "starlink":
                raise Exception("CelesTrak timeout")
            return [SatelliteFactory(norad_id=50000 + idx * 10)]

        mock_fetch.side_effect = _fetch

        result = await sync_service.sync_celestrak()

        # 9 of 10 categories succeed (1 sat each)
        assert result.records_synced == 9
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


class TestSyncAll:
    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_full_sync(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
        satellite_repo: SatelliteRepository,
    ) -> None:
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

        assert total == 13  # 3 SpaceTrack + 10 CelesTrak
        assert errors == []
        count = await satellite_repo.count()
        assert count == 13

    @patch("backend.shared.data_sources.sync_service.fetch_celestrak", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.sync_service.SpaceTrackClient")
    async def test_spacetrack_failure_celestrak_continues(
        self,
        mock_st_cls,
        mock_fetch,
        sync_service: SatelliteSyncService,
    ) -> None:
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

        assert total == 10  # only CelesTrak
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

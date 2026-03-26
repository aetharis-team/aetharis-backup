"""Pipeline e2e test fixtures -- data source -> Redis -> PostgreSQL -> API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from backend.shared.cache import RedisCache
from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.models import SatelliteCatalog
from backend.shared.data_sources.satellite_repository import SatelliteRepository
from backend.tests.factories.astronomical import _OMM_FIELDS, GpResponseFactory

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from fastapi import FastAPI


# ---------------------------------------------------------------------------
# Override _no_bootstrap: only patch ensure_catalog_populated, leave
# SatelliteRepository.count and exists_by_norad_id real so pipeline tests
# can validate the actual DB path.
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True, scope="module")
def _no_bootstrap():
    """Prevent bootstrap HTTP calls but keep DB queries real."""
    with patch(
        "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
        new_callable=AsyncMock,
    ):
        yield


@pytest.fixture(autouse=True)
def _no_rate_limit_sleep():
    """Prevent SpaceTrack rate limiter from blocking tests with 5-min sleeps (GH-470)."""
    with patch(
        "backend.shared.data_sources.spacetrack.asyncio.sleep",
        new_callable=AsyncMock,
    ):
        yield


# ---------------------------------------------------------------------------
# Override _apply_cache_override: same pattern as parent but exposes the
# FakeRedis and RedisCache instances on e2e_app.state so tests can
# pre-populate cache, inspect keys, or inject failures.
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
async def _apply_cache_override(e2e_app: FastAPI) -> AsyncGenerator[None, None]:
    """Per-test FakeRedis + RedisCache, exposed via app.state for tests."""
    from backend.core.deps import get_cache

    fake_redis = FakeRedis()
    test_cache = RedisCache(redis=fake_redis, prefix="aetharis")

    async def override_get_cache() -> RedisCache:
        return test_cache

    e2e_app.dependency_overrides[get_cache] = override_get_cache
    e2e_app.state._test_cache = test_cache
    e2e_app.state._test_redis = fake_redis
    yield
    del e2e_app.dependency_overrides[get_cache]
    await fake_redis.aclose()


# ---------------------------------------------------------------------------
# Pipeline-specific fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def pipeline_cache(e2e_app: FastAPI) -> RedisCache:
    """Return the current test's RedisCache for cache assertions / injection."""
    return e2e_app.state._test_cache


@pytest.fixture
def pipeline_redis(e2e_app: FastAPI) -> FakeRedis:
    """Return the raw FakeRedis for low-level key / TTL inspection."""
    return e2e_app.state._test_redis


@pytest_asyncio.fixture
async def seed_satellites(test_engine: AsyncEngine) -> list[Satellite]:
    """Insert realistic satellites into PostgreSQL for pipeline tests.

    Creates:
      - 5 in "stations" (NORAD 25544..25548)
      - 3 in "active"   (NORAD 40001..40003)
      - 2 in "starlink"  (NORAD 50001..50002)

    Returns the Satellite dataclass list for reference in assertions.
    """
    now = datetime.now(UTC)
    epoch_str = now.strftime("%Y-%m-%dT%H:%M:%S")

    satellites: list[Satellite] = []
    catalog_entries: list[SatelliteCatalog] = []

    configs = [
        ("stations", 25544, 5),
        ("active", 40001, 3),
        ("starlink", 50001, 2),
    ]

    for category, start_norad, count in configs:
        for i in range(count):
            norad = start_norad + i
            omm = dict(_OMM_FIELDS)
            omm["NORAD_CAT_ID"] = norad
            omm["OBJECT_NAME"] = f"PIPELINE-TEST-{norad}"
            omm["EPOCH"] = epoch_str

            sat = Satellite(
                name=f"PIPELINE-TEST-{norad}",
                norad_id=norad,
                intl_designator=f"2024-{norad:03d}A",
                omm=omm,
                epoch=now,
            )
            satellites.append(sat)
            catalog_entries.append(
                SatelliteCatalog.from_satellite(sat, source="celestrak", categories=[category])
            )

    maker = async_sessionmaker(test_engine, expire_on_commit=False)
    async with maker() as session:
        repo = SatelliteRepository(session)
        await repo.upsert_batch(catalog_entries)
        await session.commit()

    return satellites


# ---------------------------------------------------------------------------
# Helpers (not fixtures -- plain functions)
# ---------------------------------------------------------------------------


def make_gp_json_list(count: int = 3, **overrides: object) -> list[dict]:
    """Create a list of GP JSON dicts using the existing GpResponseFactory."""
    return GpResponseFactory.create_batch(count, **overrides)


def make_spacetrack_gp_list(count: int = 3, **overrides: object) -> list[dict]:
    """GP JSON with SpaceTrack-specific fields."""
    entries = GpResponseFactory.create_batch(count, **overrides)
    for entry in entries:
        entry.setdefault("OBJECT_TYPE", "PAYLOAD")
        entry.setdefault("COUNTRY_CODE", "US")
        entry.setdefault("LAUNCH_DATE", "2024-01-15")
        entry.setdefault("RCS_SIZE", "MEDIUM")
    return entries


def assert_error_response(
    resp: object,
    status_code: int,
    detail_contains: str | None = None,
) -> None:
    """Assert standard AetharisError response shape."""
    assert resp.status_code == status_code  # type: ignore[attr-defined]
    data = resp.json()  # type: ignore[attr-defined]
    assert "detail" in data
    assert "correlation_id" in data
    if detail_contains:
        assert detail_contains.lower() in data["detail"].lower()

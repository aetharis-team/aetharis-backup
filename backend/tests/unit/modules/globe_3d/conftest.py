"""Fixtures for Globe 3D module tests."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from backend.core.config import get_settings
from backend.core.models import User, UserRole
from backend.core.security import create_access_token
from backend.shared.cache import RedisCache
from backend.tests.conftest import HASHED_TEST_PASSWORD

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


@pytest.fixture
def g3d_app(test_engine: AsyncEngine, _truncate_tables: None) -> FastAPI:
    """App with Globe3DModule registered and deps overridden."""
    from backend.core.deps import get_cache, get_db
    from backend.core.exceptions import install_exception_handlers
    from backend.core.module_registry import ModuleRegistry
    from backend.modules.globe_3d import Globe3DModule

    fresh_registry = ModuleRegistry()
    fresh_registry.register(Globe3DModule())

    app = FastAPI()
    install_exception_handlers(app)
    fresh_registry.mount_routes(app)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        maker = async_sessionmaker(test_engine, expire_on_commit=False)
        async with maker() as session:
            yield session

    test_cache = RedisCache(redis=FakeRedis(), prefix="test")

    async def override_get_cache():
        return test_cache

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_cache] = override_get_cache

    return app


@pytest.fixture
async def g3d_client(g3d_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=g3d_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def g3d_auth_headers(test_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(test_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def g3d_premium_user(test_session: AsyncSession) -> User:
    """Create a PREMIUM user in the DB."""
    user = User(
        email="g3d_premium@example.com",
        hashed_password=HASHED_TEST_PASSWORD,
        role=UserRole.PREMIUM,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest.fixture
def g3d_premium_headers(g3d_premium_user) -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(g3d_premium_user.email, settings.secret_key)
    return {"Authorization": f"Bearer {token}"}


# -- Mock response factories --------------------------------------------------


def _make_mock(**attrs: Any) -> MagicMock:
    """Build a MagicMock with attributes set from kwargs."""
    m = MagicMock()
    for k, v in attrs.items():
        setattr(m, k, v)
    return m


@pytest.fixture
def mock_czml_response():
    """Factory: CZML response mock."""

    def _factory(object_count: int = 1) -> MagicMock:
        czml = [{"id": "document"}] + [{"id": f"sat_{i}"} for i in range(object_count)]
        return _make_mock(czml=czml, object_count=object_count, warnings=[], provenance=None)

    return _factory


@pytest.fixture
def mock_view_response():
    """Factory: GlobeView response mock."""

    def _factory(**overrides: Any) -> MagicMock:
        defaults = {
            "id": "00000000-0000-0000-0000-000000000001",
            "user_id": "00000000-0000-0000-0000-000000000002",
            "name": "Test",
            "description": None,
            "camera_position": {"longitude": 0, "latitude": 0, "height": 1000},
            "camera_orientation": None,
            "tracked_object_ids": None,
            "filters": None,
            "is_default": False,
            "created_at": "2026-01-01T00:00:00",
            "updated_at": None,
        }
        defaults.update(overrides)
        return _make_mock(**defaults)

    return _factory


@pytest.fixture
def mock_tracked_response():
    """Factory: TrackedObject response mock."""

    def _factory(**overrides: Any) -> MagicMock:
        defaults = {
            "id": "00000000-0000-0000-0000-000000000001",
            "user_id": "00000000-0000-0000-0000-000000000002",
            "norad_id": 25544,
            "custom_label": None,
            "custom_color": None,
            "notes": None,
            "is_favorite": False,
            "created_at": "2026-01-01T00:00:00",
        }
        defaults.update(overrides)
        return _make_mock(**defaults)

    return _factory


@pytest.fixture
def mock_ground_track_response():
    """Factory: GroundTrack response mock."""

    def _factory(norad_id: int = 25544) -> MagicMock:
        return _make_mock(norad_id=norad_id, points=[], duration_minutes=90)

    return _factory


@pytest.fixture
def mock_visibility_response():
    """Factory: Visibility response mock."""

    def _factory(**overrides: Any) -> MagicMock:
        defaults = {
            "norad_id": 25544,
            "altitude_deg": 45.2,
            "azimuth_deg": 135.6,
            "distance_km": 450.2,
            "is_visible": True,
        }
        defaults.update(overrides)
        return _make_mock(**defaults)

    return _factory


@pytest.fixture(autouse=True)
def _no_bootstrap():
    """Prevent bootstrap from making real HTTP calls during tests."""
    with (
        patch(
            "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
            new_callable=AsyncMock,
        ),
        patch(
            "backend.shared.data_sources.satellite_repository.SatelliteRepository.count",
            new_callable=AsyncMock,
            return_value=1000,
        ),
        patch(
            "backend.shared.data_sources.satellite_repository.SatelliteRepository.exists_by_norad_id",
            new_callable=AsyncMock,
            return_value=True,
        ),
    ):
        yield


@pytest.fixture
def mock_orbital_info_response():
    """Factory: OrbitalInfo response mock."""

    def _factory(**overrides: Any) -> MagicMock:
        defaults = {
            "norad_id": 25544,
            "orbit_type": "LEO",
            "inclination_deg": 51.64,
            "eccentricity": 0.0001402,
            "period_minutes": 92.87,
            "altitude_km_approx": 408.0,
            "raan_deg": 213.58,
            "arg_perigee_deg": 304.25,
            "mean_motion_rev_day": 15.49,
            "error": None,
        }
        defaults.update(overrides)
        return _make_mock(**defaults)

    return _factory

"""Tests for satellite fallback in CatalogQueryService.resolve_object (GH-544)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from fakeredis.aioredis import FakeRedis

from backend.core.exceptions import ServiceUnavailableError
from backend.modules.cosmic_queries.catalog_query_service import CatalogQueryService
from backend.shared.cache import RedisCache
from backend.shared.data_sources.models import SatelliteCatalog
from backend.shared.data_sources.vizier import SimbadError

pytestmark = pytest.mark.unit


def _make_satellite(
    *,
    norad_id: int = 25544,
    name: str = "ISS (ZARYA)",
    object_type: str = "PAYLOAD",
) -> SatelliteCatalog:
    """Build a SatelliteCatalog instance with realistic OMM fields."""
    return SatelliteCatalog(
        id=uuid.uuid4(),
        norad_id=norad_id,
        object_name=name,
        object_id="1998-067A",
        epoch=datetime(2026, 3, 27, 12, 0, 0, tzinfo=UTC),
        omm_fields={
            "OBJECT_NAME": name,
            "OBJECT_ID": "1998-067A",
            "NORAD_CAT_ID": norad_id,
            "EPOCH": "2026-03-27T12:00:00.000000",
            "MEAN_MOTION": 15.49560532,
            "ECCENTRICITY": 0.0006703,
            "INCLINATION": 51.6416,
            "RA_OF_ASC_NODE": 247.4627,
            "ARG_OF_PERICENTER": 130.536,
            "MEAN_ANOMALY": 234.8398,
            "EPHEMERIS_TYPE": 0,
            "CLASSIFICATION_TYPE": "U",
            "ELEMENT_SET_NO": 999,
            "REV_AT_EPOCH": 99999,
            "BSTAR": 0.0003229,
            "MEAN_MOTION_DOT": 0.00016,
            "MEAN_MOTION_DDOT": 0,
        },
        source="celestrak",
        categories=["stations"],
        object_type=object_type,
    )


@pytest.fixture
async def _service_deps():
    """Build CatalogQueryService with mocked VizierSource and SatelliteRepository."""
    redis = FakeRedis()
    cache = RedisCache(redis=redis, prefix="test")
    vizier = AsyncMock()
    sat_repo = AsyncMock()
    svc = CatalogQueryService(vizier=vizier, cache=cache, satellite_repo=sat_repo)
    yield svc, vizier, sat_repo
    await redis.aclose()


# -- 1. Astronomical object (SIMBAD ok, no satellite fallback) ----------------


class TestResolveAstronomical:
    """SIMBAD returns a valid result -- satellite fallback must NOT be triggered."""

    async def test_m31_returns_astronomical(self, _service_deps) -> None:
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(
            return_value={"ra": 10.6847, "dec": 41.2687, "name": "M31"}
        )

        result = await svc.resolve_object("M31")

        assert result is not None
        assert result["name"] == "M31"
        assert result["type"] == "astronomical"
        assert result.get("norad_id") is None
        sat_repo.search_by_name.assert_not_called()

    async def test_simbad_result_preserves_coords(self, _service_deps) -> None:
        svc, vizier, _ = _service_deps
        vizier.resolve_object_name = AsyncMock(
            return_value={"ra": 83.8221, "dec": -5.3911, "name": "Orion Nebula"}
        )

        result = await svc.resolve_object("Orion Nebula")

        assert result["ra"] == 83.8221
        assert result["dec"] == -5.3911


# -- 2. Satellite found after SIMBAD returns None ----------------------------


class TestResolveSatelliteFallback:
    """SIMBAD returns None -- fallback to satellite DB."""

    @patch(
        "backend.modules.cosmic_queries.catalog_query_service._sgp4_to_icrs_radec",
        return_value=(155.5, 28.3),
    )
    async def test_iss_by_name(self, _mock_sgp4, _service_deps) -> None:
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(return_value=None)
        sat_repo.search_by_name = AsyncMock(return_value=_make_satellite())

        result = await svc.resolve_object("ISS")

        assert result is not None
        assert result["type"] == "satellite"
        assert result["norad_id"] == 25544
        assert result["name"] == "ISS (ZARYA)"
        assert isinstance(result["ra"], float)
        assert isinstance(result["dec"], float)

    @patch(
        "backend.modules.cosmic_queries.catalog_query_service._sgp4_to_icrs_radec",
        return_value=(200.1, -10.5),
    )
    async def test_norad_id_lookup(self, _mock_sgp4, _service_deps) -> None:
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(return_value=None)
        sat_repo.search_by_name = AsyncMock(return_value=_make_satellite())

        result = await svc.resolve_object("25544")

        assert result is not None
        assert result["type"] == "satellite"
        assert result["norad_id"] == 25544

    async def test_not_found_returns_none(self, _service_deps) -> None:
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(return_value=None)
        sat_repo.search_by_name = AsyncMock(return_value=None)

        result = await svc.resolve_object("XYZNONEXISTENT")

        assert result is None


# -- 3. SIMBAD DOWN (SimbadError) -- satellite fallback before 503 -----------


class TestResolveSimbadDown:
    """SIMBAD raises SimbadError (503) -- try satellite DB before propagating."""

    @patch(
        "backend.modules.cosmic_queries.catalog_query_service._sgp4_to_icrs_radec",
        return_value=(100.0, 50.0),
    )
    async def test_simbad_down_satellite_found(self, _mock_sgp4, _service_deps) -> None:
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(
            side_effect=SimbadError("SIMBAD service unavailable")
        )
        sat_repo.search_by_name = AsyncMock(return_value=_make_satellite())

        result = await svc.resolve_object("ISS")

        assert result is not None
        assert result["type"] == "satellite"
        assert result["norad_id"] == 25544

    async def test_simbad_down_no_satellite_raises_503(self, _service_deps) -> None:
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(
            side_effect=SimbadError("SIMBAD service unavailable")
        )
        sat_repo.search_by_name = AsyncMock(return_value=None)

        with pytest.raises(SimbadError):
            await svc.resolve_object("M31")

    async def test_simbad_down_m31_propagates_503(self, _service_deps) -> None:
        """M31 is an astronomical object -- no satellite match, so 503."""
        svc, vizier, sat_repo = _service_deps
        vizier.resolve_object_name = AsyncMock(
            side_effect=SimbadError("SIMBAD service unavailable")
        )
        sat_repo.search_by_name = AsyncMock(return_value=None)

        with pytest.raises(ServiceUnavailableError):
            await svc.resolve_object("M31")


# -- 4. No satellite repo injected (backward compat) -------------------------


class TestNoSatelliteRepo:
    """When satellite_repo is None, the service behaves exactly like before."""

    async def test_simbad_none_no_repo(self) -> None:
        redis = FakeRedis()
        cache = RedisCache(redis=redis, prefix="test")
        vizier = AsyncMock()
        vizier.resolve_object_name = AsyncMock(return_value=None)

        svc = CatalogQueryService(vizier=vizier, cache=cache, satellite_repo=None)
        result = await svc.resolve_object("ISS")

        assert result is None
        await redis.aclose()


# -- 5. SGP4 computation (integration-level with real astropy) ----------------


class TestSGP4ToICRS:
    """Test _sgp4_to_icrs_radec produces valid RA/Dec (not mocked)."""

    def test_returns_valid_coordinates(self) -> None:
        from backend.modules.cosmic_queries.catalog_query_service import (
            _sgp4_to_icrs_radec,
        )

        sat = _make_satellite()
        ra, dec = _sgp4_to_icrs_radec(sat.omm_fields)

        # RA must be in [0, 360), Dec in [-90, 90]
        assert 0 <= ra < 360, f"RA out of range: {ra}"
        assert -90 <= dec <= 90, f"Dec out of range: {dec}"

    def test_different_satellites_give_different_coords(self) -> None:
        from backend.modules.cosmic_queries.catalog_query_service import (
            _sgp4_to_icrs_radec,
        )

        iss = _make_satellite(norad_id=25544, name="ISS (ZARYA)")
        # Modify orbital elements for a different satellite
        tiangong_omm = dict(iss.omm_fields)
        tiangong_omm["INCLINATION"] = 41.47
        tiangong_omm["MEAN_MOTION"] = 15.60
        tiangong_omm["RA_OF_ASC_NODE"] = 50.0

        ra1, dec1 = _sgp4_to_icrs_radec(iss.omm_fields)
        ra2, dec2 = _sgp4_to_icrs_radec(tiangong_omm)

        # They should not be identical (overwhelmingly likely for different orbits)
        assert (ra1, dec1) != (ra2, dec2)

"""Pipeline e2e: Celestrak -> Redis -> PostgreSQL -> Globe 3D / Launch Risk."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.shared.data_sources.celestrak import (
    CelestrakFetchError,
    Satellite,
    _parse_gp_json,
    fetch_celestrak,
)
from backend.tests.e2e.pipeline.conftest import make_gp_json_list

if TYPE_CHECKING:
    from httpx import AsyncClient

    from backend.shared.cache import RedisCache

pytestmark = pytest.mark.e2e

G3D_PREFIX = "/api/v1/modules/globe-3d"
LR_PREFIX = "/api/v1/modules/launch-risk"


# ---------------------------------------------------------------------------
# TestCelestrakHappyPath -- DB-seeded, no external mocks needed
# ---------------------------------------------------------------------------


class TestCelestrakHappyPath:
    """Verify seeded satellites flow correctly through API endpoints."""

    async def test_gp_json_to_czml(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        norad_ids = [s.norad_id for s in seed_satellites[:3]]

        resp = await e2e_client.post(
            f"{G3D_PREFIX}/czml",
            json={"norad_ids": norad_ids, "propagation_minutes": 10, "step_seconds": 60},
            headers=premium_headers,
        )

        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data["czml"], list)
        assert data["czml"][0]["id"] == "document"
        assert isinstance(data["object_count"], int)
        assert data["object_count"] >= 1
        assert isinstance(data["warnings"], list)

    async def test_orbital_info(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        norad_id = seed_satellites[0].norad_id

        resp = await e2e_client.get(
            f"{G3D_PREFIX}/orbital-info/{norad_id}",
            headers=premium_headers,
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["norad_id"] == norad_id
        assert isinstance(data.get("inclination_deg"), (int, float, type(None)))
        assert isinstance(data.get("eccentricity"), (int, float, type(None)))
        assert isinstance(data.get("period_minutes"), (int, float, type(None)))

    async def test_tle_category(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        resp = await e2e_client.get(
            f"{LR_PREFIX}/tle/stations",
            headers=premium_headers,
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["category"] == "stations"
        assert data["count"] == 5
        assert isinstance(data["satellites"], list)
        for sat in data["satellites"]:
            assert "name" in sat
            assert "norad_id" in sat
            assert "omm" in sat


# ---------------------------------------------------------------------------
# TestCelestrakAuditGaps -- CT-7, CT-3, circuit breaker
# ---------------------------------------------------------------------------


class TestCelestrakAuditGaps:
    """Test audit-discovered gaps in Celestrak pipeline."""

    async def test_missing_omm_fields_skipped(self) -> None:
        """CT-7: GP entry missing MEAN_MOTION should be filtered by _parse_gp_json."""
        entries = make_gp_json_list(3)

        # Remove MEAN_MOTION from the second entry
        del entries[1]["MEAN_MOTION"]

        result = _parse_gp_json(entries)

        assert len(result) == 2
        for sat in result:
            assert "MEAN_MOTION" in sat.omm

    async def test_limit_truncates_category(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """CT-3: fetch_celestrak(limit=200) returns exactly 200 even if source has more."""
        gp_data = make_gp_json_list(250)

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.json.return_value = gp_data

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_resp)

        with patch(
            "backend.shared.data_sources.celestrak.httpx.AsyncClient", return_value=mock_client
        ):
            result = await fetch_celestrak(pipeline_cache, category="active", limit=200)

        assert len(result) == 200

    async def test_circuit_breaker_open_stale_fallback(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """Circuit breaker open + stale cache -> returns stale without HTTP call."""
        # Seed health key: celestrak is unhealthy
        await pipeline_cache.set(
            "health",
            "celestrak",
            {
                "source": "celestrak",
                "healthy": False,
                "latency_ms": 10000.0,
                "last_checked": datetime.now(UTC).isoformat(),
                "error": "timeout",
            },
            ttl=300,
        )

        # Seed stale cache for stations
        stale_sats = [
            {
                "name": "STALE-SAT",
                "norad_id": 99999,
                "intl_designator": "2020-001A",
                "omm": {"NORAD_CAT_ID": 99999},
                "epoch": "2024-01-01T00:00:00",
            }
        ]
        await pipeline_cache.set("celestrak", "stations", stale_sats, ttl=1)
        # Expire logically (but keep physically)
        raw_key = "aetharis:celestrak:stations"
        raw = await pipeline_cache._redis.get(raw_key)
        assert raw is not None
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await pipeline_cache._redis.set(raw_key, json.dumps(payload))

        result = await fetch_celestrak(pipeline_cache, category="stations")

        assert len(result) == 1
        assert result[0].name == "STALE-SAT"


# ---------------------------------------------------------------------------
# TestCelestrakErrorPaths
# ---------------------------------------------------------------------------


class TestCelestrakErrorPaths:
    """Test Celestrak error handling and stale fallback."""

    async def test_http_error_no_stale_raises(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """No stale cache + HTTP failure -> CelestrakFetchError."""
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("Connection refused"))

        with (
            patch(
                "backend.shared.data_sources.celestrak.httpx.AsyncClient", return_value=mock_client
            ),
            pytest.raises(CelestrakFetchError),
        ):
            await fetch_celestrak(pipeline_cache, category="stations")

    async def test_http_error_with_stale_returns_stale(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """HTTP failure + stale cache available -> returns stale data."""
        stale_sats = [
            {
                "name": "STALE-ISS",
                "norad_id": 25544,
                "intl_designator": "1998-067A",
                "omm": {"NORAD_CAT_ID": 25544},
                "epoch": "2024-02-14T00:00:00",
            }
        ]
        await pipeline_cache.set("celestrak", "stations", stale_sats, ttl=1)
        # Expire logically
        raw_key = "aetharis:celestrak:stations"
        raw = await pipeline_cache._redis.get(raw_key)
        assert raw is not None
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await pipeline_cache._redis.set(raw_key, json.dumps(payload))

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("Timeout"))

        with patch(
            "backend.shared.data_sources.celestrak.httpx.AsyncClient", return_value=mock_client
        ):
            result = await fetch_celestrak(pipeline_cache, category="stations")

        assert len(result) == 1
        assert result[0].name == "STALE-ISS"


# ---------------------------------------------------------------------------
# API-level degradation
# ---------------------------------------------------------------------------


class TestCelestrakAPIDegradation:
    """Verify API endpoints degrade gracefully when Celestrak is unavailable."""

    async def test_tle_endpoint_503_when_db_unavailable(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        """GET /tle/stations returns 503 when the DB query fails."""
        from sqlalchemy.exc import OperationalError

        with patch(
            "backend.shared.data_sources.satellite_repository.SatelliteRepository.get_by_category",
            new_callable=AsyncMock,
            side_effect=OperationalError("DB connection lost", {}, Exception()),
        ):
            resp = await e2e_client.get(
                f"{LR_PREFIX}/tle/stations",
                headers=premium_headers,
            )
        assert resp.status_code == 503

    async def test_czml_endpoint_empty_norad_ids(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        """POST /czml with empty norad_ids returns 200 with object_count=0."""
        resp = await e2e_client.post(
            f"{G3D_PREFIX}/czml",
            json={"norad_ids": [], "propagation_minutes": 10, "step_seconds": 60},
            headers=premium_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["object_count"] == 0

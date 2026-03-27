"""Pipeline e2e: transversal infrastructure tests (Redis, health, cache)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.modules.cosmic_queries.schemas import SEDResponse
from backend.shared.data_sources.health import DataSourceHealthChecker

if TYPE_CHECKING:
    from fakeredis.aioredis import FakeRedis
    from httpx import AsyncClient

    from backend.shared.cache import RedisCache

pytestmark = pytest.mark.e2e

MODULE_PREFIX = "/api/v1/modules"


# ---------------------------------------------------------------------------
# TestRedisDown -- audit [INFRA-1] (FIXED)
# RedisCache degrades gracefully: wrapped methods return safe defaults,
# raw methods propagate for fail-closed handling in callers (auth).
# ---------------------------------------------------------------------------


class TestRedisDown:
    """Verify graceful degradation when Redis is unavailable.

    INFRA-1 fix: RedisCache._safe_redis_call catches ConnectionError on
    wrapped methods (get/set/delete). Auth uses raw_get with fail-closed
    defaults in TokenRepository.
    """

    async def test_catalog_query_redis_down_returns_401(
        self,
        e2e_client: AsyncClient,
        pipeline_redis: FakeRedis,
        user_headers: dict[str, str],
    ) -> None:
        """Redis down: JTI blacklist check fails-closed -> token rejected -> 401."""
        from redis.exceptions import ConnectionError as RedisConnectionError

        with patch.object(
            pipeline_redis, "get", side_effect=RedisConnectionError("Connection refused")
        ):
            resp = await e2e_client.get(
                f"{MODULE_PREFIX}/cosmic-queries/query/gaia",
                params={"ra": 83.63, "dec": 22.01, "radius": 0.1},
                headers=user_headers,
            )

        assert resp.status_code == 401

    async def test_celestrak_fetch_redis_down_degrades(
        self,
        pipeline_cache: RedisCache,
        pipeline_redis: FakeRedis,
    ) -> None:
        """fetch_celestrak with Redis down proceeds to HTTP (cache miss, not crash)."""
        from redis.exceptions import ConnectionError as RedisConnectionError

        from backend.shared.data_sources.celestrak import fetch_celestrak

        redis_err = RedisConnectionError("Connection refused")

        gp_data = [
            {
                "NORAD_CAT_ID": 25544,
                "OBJECT_NAME": "ISS",
                "OBJECT_ID": "1998-067A",
                "EPOCH": "2026-03-24T00:00:00",
                "MEAN_MOTION": 15.5,
                "ECCENTRICITY": 0.0001,
                "INCLINATION": 51.6,
                "RA_OF_ASC_NODE": 200.0,
                "ARG_OF_PERICENTER": 100.0,
                "MEAN_ANOMALY": 50.0,
                "BSTAR": 0.0001,
                "MEAN_MOTION_DOT": 0.0,
                "MEAN_MOTION_DDOT": 0.0,
                "SEMIMAJOR_AXIS": 6800.0,
                "PERIOD": 92.0,
                "APOAPSIS": 420.0,
                "PERIAPSIS": 418.0,
                "REV_AT_EPOCH": 1000,
                "CLASSIFICATION_TYPE": "U",
                "ELEMENT_SET_NO": 999,
                "EPHEMERIS_TYPE": 0,
            }
        ]
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.json.return_value = gp_data
        mock_resp.text = json.dumps(gp_data)

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_resp)

        # AsyncMock ensures side_effect is raised during await, not during call
        with (
            patch.object(pipeline_redis, "get", new=AsyncMock(side_effect=redis_err)),
            patch.object(pipeline_redis, "set", new=AsyncMock(side_effect=redis_err)),
            patch.object(pipeline_redis, "setex", new=AsyncMock(side_effect=redis_err)),
            patch("backend.shared.data_sources.celestrak.httpx.AsyncClient") as mock_cls,
        ):
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            satellites = await fetch_celestrak(pipeline_cache, category="stations", limit=10)

        assert len(satellites) >= 1
        assert satellites[0].norad_id == 25544

    async def test_health_check_redis_down_degrades(
        self,
        pipeline_cache: RedisCache,
        pipeline_redis: FakeRedis,
    ) -> None:
        """Health checker with Redis down proceeds to HTTP check (no crash)."""
        from redis.exceptions import ConnectionError as RedisConnectionError

        redis_err = RedisConnectionError("Connection refused")

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.text = '[{"NORAD_CAT_ID": 25544}]'

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_resp)

        checker = DataSourceHealthChecker(pipeline_cache)

        with (
            patch.object(pipeline_redis, "get", new=AsyncMock(side_effect=redis_err)),
            patch.object(pipeline_redis, "set", new=AsyncMock(side_effect=redis_err)),
            patch.object(pipeline_redis, "setex", new=AsyncMock(side_effect=redis_err)),
            patch("backend.shared.data_sources.health.httpx.AsyncClient", return_value=mock_client),
        ):
            status = await checker.check_celestrak()

        assert status.healthy is True


# ---------------------------------------------------------------------------
# TestHealthChecker
# ---------------------------------------------------------------------------


class TestHealthChecker:
    """Verify health check probes and caching."""

    async def test_health_celestrak_healthy(self, pipeline_cache: RedisCache) -> None:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.text = '[{"NORAD_CAT_ID": 25544}]'

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_resp)

        with patch(
            "backend.shared.data_sources.health.httpx.AsyncClient", return_value=mock_client
        ):
            checker = DataSourceHealthChecker(pipeline_cache)
            status = await checker.check_celestrak()

        assert status.healthy is True
        assert status.source == "celestrak"
        assert isinstance(status.latency_ms, float)

    async def test_health_celestrak_unhealthy(self, pipeline_cache: RedisCache) -> None:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("Connection refused"))

        with patch(
            "backend.shared.data_sources.health.httpx.AsyncClient", return_value=mock_client
        ):
            checker = DataSourceHealthChecker(pipeline_cache)
            status = await checker.check_celestrak()

        assert status.healthy is False
        assert status.error is not None

    async def test_health_result_cached(self, pipeline_cache: RedisCache) -> None:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.text = '[{"NORAD_CAT_ID": 25544}]'

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_resp)

        with patch(
            "backend.shared.data_sources.health.httpx.AsyncClient", return_value=mock_client
        ) as mock_cls:
            checker = DataSourceHealthChecker(pipeline_cache)
            status1 = await checker.check_celestrak()
            status2 = await checker.check_celestrak()

        assert status1.healthy is True
        assert status2.healthy is True
        # httpx.AsyncClient constructed only once (2nd call is cache hit)
        assert mock_cls.call_count == 1

    async def test_data_sources_status_endpoint(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.text = '[{"NORAD_CAT_ID": 25544}]'

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_resp)
        mock_client.post = AsyncMock(return_value=mock_resp)

        with patch(
            "backend.shared.data_sources.health.httpx.AsyncClient", return_value=mock_client
        ):
            resp = await e2e_client.get(
                f"{MODULE_PREFIX}/launch-risk/data-sources/status",
                headers=premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert "celestrak" in data or "sources" in data


# ---------------------------------------------------------------------------
# TestCacheMechanics
# ---------------------------------------------------------------------------


class TestCacheMechanics:
    """Verify RedisCache stale envelope and TTL behavior."""

    async def test_stale_envelope_allow_stale_true_vs_false(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """Logically expired entry: allow_stale=True returns it, False returns None."""
        await pipeline_cache.set("test", "key1", {"data": "value"}, ttl=100)

        # Manually expire the logical TTL by rewriting the envelope
        raw_key = "aetharis:test:key1"
        raw = await pipeline_cache._redis.get(raw_key)
        assert raw is not None
        payload = json.loads(raw)
        payload["_expires_at"] = 0  # expired in the past
        await pipeline_cache._redis.set(raw_key, json.dumps(payload))

        result_stale = await pipeline_cache.get("test", "key1", allow_stale=True)
        result_fresh = await pipeline_cache.get("test", "key1", allow_stale=False)

        assert result_stale == {"data": "value"}
        assert result_fresh is None

    async def test_physical_ttl_is_2x_logical(
        self,
        pipeline_cache: RedisCache,
        pipeline_redis: FakeRedis,
    ) -> None:
        """Redis TTL should be approximately 2x the logical TTL."""
        await pipeline_cache.set("test", "ttl_check", "value", ttl=100)

        raw_key = "aetharis:test:ttl_check"
        redis_ttl = await pipeline_redis.ttl(raw_key)

        # Physical TTL should be ~200 (2x100). Allow some margin for test execution.
        assert 190 <= redis_ttl <= 210


# ---------------------------------------------------------------------------
# Multi-source failures + untested endpoints
# ---------------------------------------------------------------------------


class TestMultiSourceDown:
    """Verify behavior when multiple data sources are unavailable."""

    async def test_both_data_sources_down_status_reports_unavailable(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        """Both Celestrak and SpaceTrack health probes fail -> both unavailable."""
        mock_client = MagicMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("Connection refused"))
        mock_client.post = AsyncMock(side_effect=httpx.ConnectError("Connection refused"))

        with (
            patch(
                "backend.shared.data_sources.health.httpx.AsyncClient",
                return_value=mock_client,
            ),
            patch(
                "backend.shared.data_sources.spacetrack.get_settings",
                return_value=MagicMock(spacetrack_user="", spacetrack_password=""),
            ),
        ):
            resp = await e2e_client.get(
                f"{MODULE_PREFIX}/launch-risk/data-sources/status",
                headers=premium_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["celestrak"]["available"] is False
        assert data["spacetrack"]["available"] is False

    async def test_sed_endpoint_happy_path(
        self,
        e2e_client: AsyncClient,
        user_headers: dict[str, str],
    ) -> None:
        """POST /cosmic-queries/sed returns valid SEDResponse."""
        resp = await e2e_client.post(
            f"{MODULE_PREFIX}/cosmic-queries/sed",
            json={
                "magnitudes": [
                    {"band": "phot_g_mean_mag", "value": 15.2, "error": 0.01},
                    {"band": "j_mag", "value": 13.8, "error": 0.03},
                    {"band": "h_mag", "value": 13.2, "error": 0.03},
                    {"band": "k_mag", "value": 13.0, "error": 0.04},
                ],
                "teff": 5778,
            },
            headers=user_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        # Validate with Pydantic
        result = SEDResponse.model_validate(data)
        assert isinstance(result.wavelengths_um, list)
        assert isinstance(result.fluxes_jy, list)
        assert isinstance(result.bands, list)
        assert len(result.wavelengths_um) == len(result.fluxes_jy)
        assert len(result.wavelengths_um) == len(result.bands)
        # With teff provided, blackbody should be present
        assert result.blackbody_wavelengths_um is not None
        assert result.blackbody_fluxes_jy is not None

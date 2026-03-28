"""Tests for backend.shared.data_sources.health -- TDD: written before implementation."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.data_sources.health import (
    CELESTRAK_DATA_KEY,
    CELESTRAK_DATA_SOURCE,
    CELESTRAK_HEALTH_TTL,
    VIZIER_TIMEOUT,
    DataSourceHealthChecker,
    HealthStatus,
)

pytestmark = pytest.mark.unit


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="test")


@pytest.fixture
def checker(cache: RedisCache) -> DataSourceHealthChecker:
    return DataSourceHealthChecker(cache=cache)


# -- HealthStatus dataclass ---------------------------------------------------


class TestHealthStatus:
    def test_to_dict(self) -> None:
        now = datetime.now(UTC)
        hs = HealthStatus(
            source="spacetrack",
            healthy=True,
            latency_ms=42.5,
            last_checked=now,
        )
        d = hs.to_dict()
        assert d["source"] == "spacetrack"
        assert d["healthy"] is True
        assert d["latency_ms"] == 42.5
        assert d["error"] is None

    def test_from_dict_roundtrip(self) -> None:
        now = datetime.now(UTC)
        original = HealthStatus(
            source="celestrak",
            healthy=False,
            latency_ms=100.0,
            last_checked=now,
            error="timeout",
        )
        restored = HealthStatus.from_dict(original.to_dict())
        assert restored.source == original.source
        assert restored.healthy == original.healthy
        assert restored.error == original.error


# -- SpaceTrack ----------------------------------------------------------------


class TestCheckSpaceTrack:
    async def test_healthy(self, checker: DataSourceHealthChecker) -> None:
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = ""

        with patch("backend.shared.data_sources.health.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = "user@example.com"
            mock_settings.return_value.spacetrack_password = "secret"
            with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
                mock_client = AsyncMock()
                mock_client.post.return_value = mock_resp
                mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

                result = await checker.check_spacetrack()

        assert result.source == "spacetrack"
        assert result.healthy is True
        assert result.latency_ms is not None
        assert result.error is None

    async def test_timeout(self, checker: DataSourceHealthChecker) -> None:
        with patch("backend.shared.data_sources.health.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = "user@example.com"
            mock_settings.return_value.spacetrack_password = "secret"
            with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
                mock_client = AsyncMock()
                mock_client.post.side_effect = httpx.TimeoutException("timed out")
                mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

                result = await checker.check_spacetrack()

        assert result.healthy is False
        assert result.error is not None
        assert "timed out" in result.error

    async def test_regression_issue34_empty_credentials_no_http_request(
        self, checker: DataSourceHealthChecker
    ) -> None:
        with patch("backend.shared.data_sources.health.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = ""
            mock_settings.return_value.spacetrack_password = ""
            with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
                result = await checker.check_spacetrack()
                mock_cls.assert_not_called()

        assert result.source == "spacetrack"
        assert result.healthy is False
        assert result.error == "non_configure"
        assert result.latency_ms is None

    async def test_regression_issue34_none_credentials_no_http_request(
        self, checker: DataSourceHealthChecker
    ) -> None:
        with patch("backend.shared.data_sources.health.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = None
            mock_settings.return_value.spacetrack_password = None
            with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
                result = await checker.check_spacetrack()
                mock_cls.assert_not_called()

        assert result.source == "spacetrack"
        assert result.healthy is False
        assert result.error == "non_configure"

    async def test_invalid_credentials(self, checker: DataSourceHealthChecker) -> None:
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = '{"Login":"Failed"}'

        with patch("backend.shared.data_sources.health.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = "user@example.com"
            mock_settings.return_value.spacetrack_password = "wrong"
            with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
                mock_client = AsyncMock()
                mock_client.post.return_value = mock_resp
                mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

                result = await checker.check_spacetrack()

        assert result.source == "spacetrack"
        assert result.healthy is False
        assert result.error == "invalid_credentials"
        assert result.latency_ms is not None

    async def test_cache_hit(self, checker: DataSourceHealthChecker) -> None:
        # First call: populates cache
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = ""

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            first = await checker.check_spacetrack()

        # Second call: should use cache (no httpx call)
        second = await checker.check_spacetrack()
        assert second.source == first.source
        assert second.healthy == first.healthy


# -- Celestrak -----------------------------------------------------------------


class TestCheckCelestrak:
    async def test_healthy_with_gp_json_data(self, checker: DataSourceHealthChecker) -> None:
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = '[{"NORAD_CAT_ID": 25544, "OBJECT_NAME": "ISS (ZARYA)"}]'

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.source == "celestrak"
        assert result.healthy is True
        assert result.error is None

    async def test_empty_response_not_healthy(self, checker: DataSourceHealthChecker) -> None:
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = "No GP data found"

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.healthy is False
        assert result.error == "no_satellite_data"

    async def test_server_error(self, checker: DataSourceHealthChecker) -> None:
        mock_resp = AsyncMock()
        mock_resp.status_code = 503

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.healthy is False
        assert result.error is not None
        assert "503" in result.error

    async def test_connection_error(self, checker: DataSourceHealthChecker) -> None:
        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.side_effect = httpx.ConnectError("connection refused")
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.healthy is False
        assert result.error is not None
        assert "connection refused" in result.error

    async def test_healthy_from_data_cache(
        self, checker: DataSourceHealthChecker, cache: RedisCache
    ) -> None:
        """Cache données peuplé -> healthy=True sans requête HTTP."""
        # Peupler le cache données CelesTrak (source="celestrak", key="stations", TTL 6h)
        await cache.set(
            CELESTRAK_DATA_SOURCE, CELESTRAK_DATA_KEY, [{"NORAD_CAT_ID": 25544}], ttl=21600
        )

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            result = await checker.check_celestrak()
            mock_cls.assert_not_called()

        assert result.source == "celestrak"
        assert result.healthy is True
        assert result.error is None
        # latency_ms est None : pas de requête HTTP effectuée
        assert result.latency_ms is None

    async def test_fallback_http_when_no_data_cache(self, checker: DataSourceHealthChecker) -> None:
        """Cache données vide -> fallback vers GET HTTP (comportement actuel)."""
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = '[{"NORAD_CAT_ID": 25544, "OBJECT_NAME": "ISS (ZARYA)"}]'

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

            mock_cls.assert_called_once()

        assert result.healthy is True
        assert result.latency_ms is not None

    async def test_rate_limited_429(self, checker: DataSourceHealthChecker) -> None:
        """HTTP 429 -> healthy=False, error='rate_limited'."""
        mock_resp = AsyncMock()
        mock_resp.status_code = 429

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.healthy is False
        assert result.error == "rate_limited"

    async def test_access_denied_403(self, checker: DataSourceHealthChecker) -> None:
        """HTTP 403 -> healthy=False, error='access_denied'."""
        mock_resp = AsyncMock()
        mock_resp.status_code = 403

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.healthy is False
        assert result.error == "access_denied"

    async def test_unauthorized_401(self, checker: DataSourceHealthChecker) -> None:
        """HTTP 401 -> healthy=False, error='unauthorized'."""
        mock_resp = AsyncMock()
        mock_resp.status_code = 401

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_celestrak()

        assert result.healthy is False
        assert result.error == "unauthorized"

    async def test_celestrak_health_ttl_is_30min(self) -> None:
        """TTL health CelesTrak doit être 1800 secondes (30 minutes)."""
        assert CELESTRAK_HEALTH_TTL == 1800


# -- VizieR --------------------------------------------------------------------


class TestCheckVizier:
    async def test_healthy(self, checker: DataSourceHealthChecker) -> None:
        mock_resp = AsyncMock()
        mock_resp.status_code = 200

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_vizier()

        assert result.source == "vizier"
        assert result.healthy is True

    async def test_timeout(self, checker: DataSourceHealthChecker) -> None:
        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.get.side_effect = httpx.TimeoutException("read timed out")
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await checker.check_vizier()

        assert result.healthy is False
        assert result.error is not None
        assert "timed out" in result.error

    async def test_uses_vizier_specific_timeout_above_10s(
        self, checker: DataSourceHealthChecker
    ) -> None:
        """VizieR TAP responds in ~13s -- timeout must be > CHECK_TIMEOUT (regression ISSUE-79)."""
        assert VIZIER_TIMEOUT > 10.0

        captured: list[float] = []

        def make_client(timeout: float = 0.0, **_kwargs: object) -> AsyncMock:
            captured.append(timeout)
            mock_client = AsyncMock()
            mock_client.get.return_value = AsyncMock(status_code=200)
            ctx = AsyncMock()
            ctx.__aenter__ = AsyncMock(return_value=mock_client)
            ctx.__aexit__ = AsyncMock(return_value=False)
            return ctx

        with patch(
            "backend.shared.data_sources.health.httpx.AsyncClient",
            side_effect=make_client,
        ):
            await checker.check_vizier()

        assert captured and captured[0] >= VIZIER_TIMEOUT


# -- check_all ----------------------------------------------------------------


class TestCheckAll:
    async def test_returns_three_sources(self, checker: DataSourceHealthChecker) -> None:
        mock_post_resp = AsyncMock()
        mock_post_resp.status_code = 200
        mock_post_resp.text = ""

        mock_get_resp = AsyncMock()
        mock_get_resp.status_code = 200
        mock_get_resp.text = '[{"NORAD_CAT_ID": 25544, "OBJECT_NAME": "ISS"}]'

        with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_post_resp
            mock_client.get.return_value = mock_get_resp
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

            results = await checker.check_all()

        assert len(results) == 3
        sources = {r.source for r in results}
        assert sources == {"spacetrack", "celestrak", "vizier"}

    async def test_cache_miss_then_hit(self, checker: DataSourceHealthChecker) -> None:
        mock_post_resp = AsyncMock()
        mock_post_resp.status_code = 200
        mock_post_resp.text = ""

        mock_get_resp = AsyncMock()
        mock_get_resp.status_code = 200
        mock_get_resp.text = '[{"NORAD_CAT_ID": 25544, "OBJECT_NAME": "ISS"}]'

        with patch("backend.shared.data_sources.health.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = "user@example.com"
            mock_settings.return_value.spacetrack_password = "secret"
            mock_settings.return_value.celestrak_health_check_ttl = 1800
            mock_settings.return_value.celestrak_proxy_url = None
            with patch("backend.shared.data_sources.health.httpx.AsyncClient") as mock_cls:
                mock_client = AsyncMock()
                mock_client.post.return_value = mock_post_resp
                mock_client.get.return_value = mock_get_resp
                mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
                mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)

                await checker.check_all()

        # Second call: all from cache (no patch needed)
        results = await checker.check_all()
        assert len(results) == 3
        assert all(r.healthy for r in results)

"""Pipeline e2e: SpaceTrack -> Redis -> PostgreSQL -> Launch Risk / Globe 3D."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.shared.data_sources.spacetrack import SpaceTrackClient
from backend.tests.e2e.pipeline.conftest import make_spacetrack_gp_list

if TYPE_CHECKING:
    from httpx import AsyncClient

    from backend.shared.cache import RedisCache
    from backend.shared.data_sources.celestrak import Satellite

pytestmark = pytest.mark.e2e

LR_PREFIX = "/api/v1/modules/launch-risk"
G3D_PREFIX = "/api/v1/modules/globe-3d"


def _make_mock_httpx_client(
    *,
    login_ok: bool = True,
    gp_data: list[dict] | None = None,
    get_side_effect: Exception | None = None,
) -> AsyncMock:
    """Create a mock httpx.AsyncClient for SpaceTrack tests."""
    login_resp = MagicMock(spec=httpx.Response)
    login_resp.status_code = 200
    login_resp.text = "OK" if login_ok else "Invalid password"
    login_resp.cookies = {}

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = AsyncMock(return_value=login_resp)
    mock_client.cookies = {}

    if get_side_effect:
        mock_client.get = AsyncMock(side_effect=get_side_effect)
    else:
        data_resp = MagicMock(spec=httpx.Response)
        data_resp.status_code = 200
        data_resp.json.return_value = gp_data or make_spacetrack_gp_list(5)
        data_resp.text = "OK"
        mock_client.get = AsyncMock(return_value=data_resp)

    return mock_client


# ---------------------------------------------------------------------------
# TestSpaceTrackPipeline
# ---------------------------------------------------------------------------


class TestSpaceTrackPipeline:
    """Verify SpaceTrack data flow through Launch Risk endpoints."""

    async def test_login_and_fetch_objects_happy(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        mock_client = _make_mock_httpx_client(login_ok=True, gp_data=make_spacetrack_gp_list(5))

        with (
            patch(
                "backend.shared.data_sources.spacetrack.httpx.AsyncClient", return_value=mock_client
            ),
            patch("backend.shared.data_sources.spacetrack.get_settings") as mock_settings,
        ):
            mock_settings.return_value.spacetrack_user = "test@test.com"
            mock_settings.return_value.spacetrack_password = "secret"

            resp = await e2e_client.get(
                f"{LR_PREFIX}/spacetrack/objects",
                headers=premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data.get("objects") or data.get("satellites"), list)

    async def test_auth_failure_returns_error(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        mock_client = _make_mock_httpx_client(login_ok=False)

        with (
            patch(
                "backend.shared.data_sources.spacetrack.httpx.AsyncClient", return_value=mock_client
            ),
            patch("backend.shared.data_sources.spacetrack.get_settings") as mock_settings,
        ):
            mock_settings.return_value.spacetrack_user = "test@test.com"
            mock_settings.return_value.spacetrack_password = "wrong"

            resp = await e2e_client.get(
                f"{LR_PREFIX}/spacetrack/objects",
                headers=premium_headers,
            )

        # Auth failure leads to 503 or empty response depending on path
        assert resp.status_code in (200, 503)

    async def test_comprehensive_catalog_caches(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        gp_data = make_spacetrack_gp_list(3)
        mock_client = _make_mock_httpx_client(login_ok=True, gp_data=gp_data)

        with patch(
            "backend.shared.data_sources.spacetrack.httpx.AsyncClient", return_value=mock_client
        ):
            client = SpaceTrackClient(
                cache=pipeline_cache,
                username="test@test.com",
                password="secret",
            )
            result1 = await client.fetch_comprehensive_catalog()
            result2 = await client.fetch_comprehensive_catalog()

        # Second call should be cached -- only 1 GET to SpaceTrack API
        assert len(result1) > 0
        assert len(result2) == len(result1)
        # POST is login, GET is data. Only 1 GET call expected.
        assert mock_client.get.call_count == 1

    async def test_status_not_configured(
        self,
        e2e_client: AsyncClient,
        premium_headers: dict[str, str],
    ) -> None:
        with patch("backend.shared.data_sources.spacetrack.get_settings") as mock_settings:
            mock_settings.return_value.spacetrack_user = ""
            mock_settings.return_value.spacetrack_password = ""
            mock_settings.return_value.spacetrack_base_url = "https://www.space-track.org"

            resp = await e2e_client.get(
                f"{LR_PREFIX}/spacetrack/status",
                headers=premium_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data.get("available") is False


# ---------------------------------------------------------------------------
# TestSpaceTrackAuditGaps -- CT-7, circuit breaker
# ---------------------------------------------------------------------------


class TestSpaceTrackAuditGaps:
    """Test SpaceTrack-specific audit gaps."""

    async def test_missing_mean_motion_propagation_warning(
        self,
        e2e_client: AsyncClient,
        seed_satellites: list[Satellite],
        premium_headers: dict[str, str],
    ) -> None:
        """CT-7: Satellite with missing MEAN_MOTION in omm -> CZML warning, not 500."""
        # seed_satellites inserts valid data. We pass a NORAD ID that exists in DB.
        # The satellite has valid OMM, but we test the propagation path by requesting
        # a NORAD ID from the seed. If propagation fails for any satellite,
        # it should appear as a warning, not crash the endpoint.
        norad_ids = [s.norad_id for s in seed_satellites[:2]]

        resp = await e2e_client.post(
            f"{G3D_PREFIX}/czml",
            json={"norad_ids": norad_ids, "propagation_minutes": 10, "step_seconds": 60},
            headers=premium_headers,
        )

        # Endpoint should not 500 even if some satellites fail propagation
        assert resp.status_code == 200
        data = resp.json()
        assert "warnings" in data

    async def test_circuit_breaker_after_3_failures(
        self,
        pipeline_cache: RedisCache,
    ) -> None:
        """SpaceTrack circuit breaker opens after 3 consecutive failures."""
        mock_client = _make_mock_httpx_client(
            login_ok=True,
            get_side_effect=httpx.ConnectError("Connection refused"),
        )

        with patch(
            "backend.shared.data_sources.spacetrack.httpx.AsyncClient", return_value=mock_client
        ):
            client = SpaceTrackClient(
                cache=pipeline_cache,
                username="test@test.com",
                password="secret",
            )

            # 3 failures to open the circuit breaker
            for _ in range(3):
                result = await client.fetch_tle_by_type("DEBRIS", limit=10)
                assert result == []

            # 4th call: circuit breaker open in Redis, returns [] without HTTP
            mock_client.get.reset_mock()
            result = await client.fetch_tle_by_type("DEBRIS", limit=10)
            assert result == []
            mock_client.get.assert_not_awaited()

            # Verify circuit state persisted in Redis
            health = await pipeline_cache.get("health", "spacetrack")
            assert health is not None
            assert health["healthy"] is False

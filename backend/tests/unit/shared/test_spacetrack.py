"""Tests for backend.shared.data_sources.spacetrack -- Space-Track API client."""

import asyncio
import json
import time
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.shared.data_sources.spacetrack import (
    SpaceObject,
    SpaceTrackClient,
    _reconstruct_objects,
    objects_to_dataframe,
)

pytestmark = pytest.mark.unit

# OMM fields for ISS
_ISS_OMM: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "98067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00Z",
    "MEAN_MOTION": 15.4971,
    "ECCENTRICITY": 0.0006703,
    "INCLINATION": 51.64,
    "RA_OF_ASC_NODE": 208.9163,
    "ARG_OF_PERICENTER": 35.158,
    "MEAN_ANOMALY": 325.0249,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
    "OBJECT_TYPE": "PAYLOAD",
    "COUNTRY_CODE": "US",
    "LAUNCH_DATE": "1998-11-20",
    "RCS_SIZE": "LARGE",
}


def _mock_response(
    status_code: int = 200,
    json_data: list | dict | None = None,
    text: str = "OK",
) -> MagicMock:
    """Create a mock httpx.Response."""
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.text = text
    if json_data is not None:
        resp.json.return_value = json_data
    resp.raise_for_status = MagicMock()
    if status_code >= 400:
        resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            f"{status_code}",
            request=MagicMock(),
            response=resp,
        )
    return resp


@pytest.fixture
def sample_object():
    return SpaceObject(
        name="ISS (ZARYA)",
        norad_id=25544,
        intl_designator="98067A",
        object_type="PAYLOAD",
        country="US",
        launch_date="1998-11-20",
        rcs_size="LARGE",
        omm=dict(_ISS_OMM),
        epoch=datetime(2024, 1, 1, 12, 0, tzinfo=UTC),
    )


@pytest.fixture
def mock_gp_response():
    return [dict(_ISS_OMM)]


@pytest.fixture
def client(cache):
    with patch("backend.shared.data_sources.spacetrack.get_settings") as mock_settings:
        mock_settings.return_value.spacetrack_user = "testuser"
        mock_settings.return_value.spacetrack_password = "testpass"
        return SpaceTrackClient(cache=cache)


# ---------------------------------------------------------------------------
# SpaceObject dataclass
# ---------------------------------------------------------------------------


class TestSpaceObject:
    def test_to_dict(self, sample_object):
        d = sample_object.to_dict()
        assert d["name"] == "ISS (ZARYA)"
        assert d["norad_id"] == 25544
        assert d["object_type"] == "PAYLOAD"
        assert d["epoch"] == "2024-01-01T12:00:00+00:00"
        assert "omm" in d

    def test_to_dict_none_epoch(self):
        obj = SpaceObject(
            name="X",
            norad_id=1,
            intl_designator="",
            object_type="DEBRIS",
            country="",
            launch_date=None,
            rcs_size=None,
            omm={},
            epoch=None,
        )
        assert obj.to_dict()["epoch"] is None


# ---------------------------------------------------------------------------
# Client init / lifecycle
# ---------------------------------------------------------------------------


class TestSpaceTrackClientInit:
    def test_is_configured(self, client):
        assert client.is_configured() is True

    def test_not_configured(self, cache):
        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = ""
            ms.return_value.spacetrack_password = ""
            c = SpaceTrackClient(cache=cache, username="", password="")
            assert c.is_configured() is False

    async def test_close(self, client):
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        client._client = mock_httpx
        await client.close()
        mock_httpx.aclose.assert_awaited_once()
        assert client._client is None

    async def test_close_no_client(self, client):
        client._client = None
        await client.close()
        assert client._client is None

    async def test_async_context_manager(self, cache):
        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = "u"
            ms.return_value.spacetrack_password = "p"
            async with SpaceTrackClient(cache=cache) as c:
                assert c.is_configured()


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


class TestLogin:
    async def test_success(self, client):
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.post.return_value = _mock_response(200, text="Login OK")
        client._client = mock_httpx
        assert await client.login() is True
        assert client._authenticated is True

    async def test_not_configured(self, cache):
        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = ""
            ms.return_value.spacetrack_password = ""
            c = SpaceTrackClient(cache=cache, username="", password="")
            assert await c.login() is False

    async def test_invalid_credentials(self, client):
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.post.return_value = _mock_response(200, text="Invalid username")
        client._client = mock_httpx
        assert await client.login() is False
        assert client._authenticated is False

    async def test_non_200_status(self, client):
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.post.return_value = _mock_response(401, text="Unauthorized")
        client._client = mock_httpx
        assert await client.login() is False

    async def test_http_error(self, client):
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.post.side_effect = httpx.HTTPError("connection failed")
        client._client = mock_httpx
        assert await client.login() is False


# ---------------------------------------------------------------------------
# _ensure_auth
# ---------------------------------------------------------------------------


class TestEnsureAuth:
    async def test_already_authenticated(self, client):
        client._authenticated = True
        assert await client._ensure_auth() is True

    async def test_calls_login(self, client):
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.post.return_value = _mock_response(200, text="OK")
        client._client = mock_httpx
        assert await client._ensure_auth() is True
        assert client._authenticated is True


# ---------------------------------------------------------------------------
# _request (retry / re-auth)
# ---------------------------------------------------------------------------


class TestRequestMethod:
    async def test_success(self, client):
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx
        resp = await client._request("https://example.com")
        assert resp.status_code == 200

    async def test_reauth_on_401(self, client):
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(
            side_effect=[
                _mock_response(401),
                _mock_response(200, json_data=[]),
            ]
        )
        mock_httpx.post.return_value = _mock_response(200, text="OK")
        client._client = mock_httpx
        resp = await client._request("https://example.com")
        assert resp.status_code == 200
        assert mock_httpx.get.await_count == 2

    async def test_retry_on_502(self, client):
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(
            side_effect=[
                _mock_response(502),
                _mock_response(200, json_data=[]),
            ]
        )
        client._client = mock_httpx
        with patch("asyncio.sleep", new_callable=AsyncMock):
            resp = await client._request("https://example.com")
        assert resp.status_code == 200

    async def test_connect_error_retries(self, client):
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(
            side_effect=[
                httpx.ConnectError("refused"),
                _mock_response(200, json_data=[]),
            ]
        )
        client._client = mock_httpx
        with patch("asyncio.sleep", new_callable=AsyncMock):
            resp = await client._request("https://example.com")
        assert resp.status_code == 200

    async def test_exhausted_retries(self, client):
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
        client._client = mock_httpx
        with (
            patch("asyncio.sleep", new_callable=AsyncMock),
            pytest.raises(httpx.ConnectError),
        ):
            await client._request("https://example.com")


# ---------------------------------------------------------------------------
# fetch_tle_by_type
# ---------------------------------------------------------------------------


class TestFetchTleByType:
    async def test_success(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_tle_by_type("PAYLOAD", limit=10)
        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"

    async def test_auth_fails(self, cache):
        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = ""
            ms.return_value.spacetrack_password = ""
            c = SpaceTrackClient(cache=cache, username="", password="")
            result = await c.fetch_tle_by_type("DEBRIS")
            assert result == []

    async def test_http_error(self, client):
        client._authenticated = True
        client._request = AsyncMock(side_effect=httpx.HTTPError("error"))
        result = await client.fetch_tle_by_type("DEBRIS")
        assert result == []

    async def test_json_decode_error(self, client):
        client._authenticated = True
        mock_resp = MagicMock()
        mock_resp.json.side_effect = json.JSONDecodeError("err", "", 0)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_tle_by_type("DEBRIS")
        assert result == []


# ---------------------------------------------------------------------------
# Wrapper methods
# ---------------------------------------------------------------------------


class TestFetchWrappers:
    async def test_fetch_debris(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_debris(limit=10)
        assert len(result) == 1

    async def test_fetch_rocket_bodies(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_rocket_bodies(limit=10)
        assert len(result) == 1

    async def test_fetch_active_payloads(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_active_payloads(limit=10)
        assert len(result) == 1

    async def test_fetch_all_objects(self, client):
        """fetch_all_objects delegates to fetch_comprehensive_catalog and filters by type."""
        payload = SpaceObject(
            name="SAT-1",
            norad_id=1,
            intl_designator="01A",
            object_type="PAYLOAD",
            country="US",
            launch_date="2024-01-01",
            rcs_size="LARGE",
            omm=dict(_ISS_OMM),
        )
        rocket = SpaceObject(
            name="RB-1",
            norad_id=2,
            intl_designator="01B",
            object_type="ROCKET BODY",
            country="US",
            launch_date="2024-01-01",
            rcs_size="MEDIUM",
            omm=dict(_ISS_OMM),
        )
        debris = SpaceObject(
            name="DEB-1",
            norad_id=3,
            intl_designator="01C",
            object_type="DEBRIS",
            country="US",
            launch_date="2024-01-01",
            rcs_size="SMALL",
            omm=dict(_ISS_OMM),
        )
        catalog = [payload, rocket, debris]
        client.fetch_comprehensive_catalog = AsyncMock(return_value=catalog)
        result = await client.fetch_all_objects(limit_per_type=10)
        assert len(result) == 3
        client.fetch_comprehensive_catalog.assert_awaited_once_with(use_cache=True)

    async def test_fetch_all_objects_filters_and_limits(self, client):
        """fetch_all_objects filters by OBJECT_TYPE and respects limit_per_type."""
        # Create 3 PAYLOAD + 2 DEBRIS objects, no ROCKET BODY
        payloads = [
            SpaceObject(
                name=f"SAT-{i}",
                norad_id=i,
                intl_designator=f"0{i}A",
                object_type="PAYLOAD",
                country="US",
                launch_date="2024-01-01",
                rcs_size="LARGE",
                omm=dict(_ISS_OMM),
            )
            for i in range(1, 4)
        ]
        debris = [
            SpaceObject(
                name=f"DEB-{i}",
                norad_id=10 + i,
                intl_designator=f"0{i}C",
                object_type="DEBRIS",
                country="US",
                launch_date="2024-01-01",
                rcs_size="SMALL",
                omm=dict(_ISS_OMM),
            )
            for i in range(1, 3)
        ]
        catalog = payloads + debris
        client.fetch_comprehensive_catalog = AsyncMock(return_value=catalog)

        # limit_per_type=2 should cap PAYLOAD at 2, DEBRIS at 2, ROCKET BODY at 0
        result = await client.fetch_all_objects(limit_per_type=2)
        assert len(result) == 4  # 2 PAYLOAD + 0 ROCKET BODY + 2 DEBRIS
        types = [o.object_type for o in result]
        assert types.count("PAYLOAD") == 2
        assert types.count("DEBRIS") == 2
        assert types.count("ROCKET BODY") == 0

    async def test_fetch_all_objects_timeout(self, client):
        """fetch_all_objects returns [] on timeout."""

        async def slow_catalog(use_cache=True):
            await asyncio.sleep(10)
            return []

        client.fetch_comprehensive_catalog = AsyncMock(side_effect=slow_catalog)
        result = await client.fetch_all_objects(limit_per_type=10, total_timeout=0.01)
        assert result == []

    async def test_fetch_all_objects_empty_catalog(self, client):
        """fetch_all_objects returns [] when catalog is empty."""
        client.fetch_comprehensive_catalog = AsyncMock(return_value=[])
        result = await client.fetch_all_objects(limit_per_type=10)
        assert result == []


# ---------------------------------------------------------------------------
# fetch_comprehensive_catalog (cache integration)
# ---------------------------------------------------------------------------


class TestFetchComprehensiveCatalog:
    async def test_cache_hit(self, client, sample_object):
        await client._cache.set(
            "spacetrack",
            "comprehensive_catalog",
            [sample_object.to_dict()],
            ttl=3600,
        )
        result = await client.fetch_comprehensive_catalog()
        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"

    async def test_cache_miss_fetches(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_comprehensive_catalog()
        assert len(result) == 1
        cached = await client._cache.get("spacetrack", "comprehensive_catalog")
        assert cached is not None

    async def test_force_refresh(self, client, sample_object, mock_gp_response):
        await client._cache.set(
            "spacetrack",
            "comprehensive_catalog",
            [sample_object.to_dict()],
            ttl=3600,
        )
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_comprehensive_catalog(force_refresh=True)
        assert len(result) == 1

    async def test_stale_fallback_auth_fail(self, client, sample_object):
        await client._cache.set(
            "spacetrack",
            "comprehensive_catalog",
            [sample_object.to_dict()],
            ttl=3600,
        )
        client.username = ""
        client.password = ""
        result = await client.fetch_comprehensive_catalog(force_refresh=True)
        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"

    async def test_http_error_stale_fallback(self, client, sample_object):
        await client._cache.set(
            "spacetrack",
            "comprehensive_catalog",
            [sample_object.to_dict()],
            ttl=3600,
        )
        client._authenticated = True
        client._request = AsyncMock(side_effect=httpx.HTTPError("error"))
        result = await client.fetch_comprehensive_catalog(force_refresh=True)
        assert len(result) == 1

    async def test_json_error_stale_fallback(self, client, sample_object):
        await client._cache.set(
            "spacetrack",
            "comprehensive_catalog",
            [sample_object.to_dict()],
            ttl=3600,
        )
        client._authenticated = True
        mock_resp = MagicMock()
        mock_resp.json.side_effect = json.JSONDecodeError("err", "", 0)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_comprehensive_catalog(force_refresh=True)
        assert len(result) == 1

    async def test_no_cache_no_auth(self, cache):
        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = ""
            ms.return_value.spacetrack_password = ""
            c = SpaceTrackClient(cache=cache, username="", password="")
            result = await c.fetch_comprehensive_catalog()
            assert result == []


# ---------------------------------------------------------------------------
# fetch_by_norad_ids
# ---------------------------------------------------------------------------


class TestFetchByNoradIds:
    async def test_success(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_by_norad_ids([25544])
        assert len(result) == 1

    async def test_empty_ids(self, client):
        client._authenticated = True
        result = await client.fetch_by_norad_ids([])
        assert result == []

    async def test_invalid_ids_filtered(self, client):
        client._authenticated = True
        result = await client.fetch_by_norad_ids([0, -1, -5])
        assert result == []

    async def test_auth_fails(self, cache):
        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = ""
            ms.return_value.spacetrack_password = ""
            c = SpaceTrackClient(cache=cache, username="", password="")
            result = await c.fetch_by_norad_ids([25544])
            assert result == []

    async def test_batch_splitting(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_by_norad_ids(list(range(1, 401)))
        assert client._request.await_count == 2
        assert len(result) == 2  # 1 per batch

    async def test_error_in_batch_continues(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(side_effect=[httpx.HTTPError("batch 1 error"), mock_resp])
        result = await client.fetch_by_norad_ids(list(range(1, 401)))
        assert len(result) == 1  # Only batch 2 succeeded


# ---------------------------------------------------------------------------
# _parse_gp_response
# ---------------------------------------------------------------------------


class TestParseGpResponse:
    def test_valid(self, client, mock_gp_response):
        result = client._parse_gp_response(mock_gp_response)
        assert len(result) == 1
        assert result[0].norad_id == 25544
        assert result[0].omm["MEAN_MOTION"] == 15.4971

    def test_norad_id_zero(self, client):
        data = [dict(_ISS_OMM, NORAD_CAT_ID="0")]
        assert client._parse_gp_response(data) == []

    def test_norad_id_missing(self, client):
        entry = dict(_ISS_OMM)
        del entry["NORAD_CAT_ID"]
        assert client._parse_gp_response([entry]) == []

    def test_invalid_epoch(self, client):
        data = [dict(_ISS_OMM, EPOCH="not-a-date")]
        result = client._parse_gp_response(data)
        assert len(result) == 1
        assert result[0].epoch is None

    def test_defaults_for_optional_fields(self, client):
        entry = dict(_ISS_OMM)
        del entry["OBJECT_NAME"]
        del entry["OBJECT_TYPE"]
        del entry["COUNTRY_CODE"]
        del entry["LAUNCH_DATE"]
        del entry["RCS_SIZE"]
        result = client._parse_gp_response([entry])
        assert len(result) == 1
        assert result[0].name == "UNKNOWN"
        assert result[0].object_type == "UNKNOWN"
        assert result[0].country == ""

    def test_missing_mean_motion_rejected(self, client):
        entry = dict(_ISS_OMM)
        del entry["MEAN_MOTION"]
        assert client._parse_gp_response([entry]) == []

    def test_missing_eccentricity_rejected(self, client):
        entry = dict(_ISS_OMM)
        del entry["ECCENTRICITY"]
        assert client._parse_gp_response([entry]) == []

    def test_missing_multiple_omm_fields_rejected(self, client):
        minimal = {
            "NORAD_CAT_ID": "12345",
            "EPOCH": "2024-01-01T12:00:00Z",
        }
        assert client._parse_gp_response([minimal]) == []

    def test_mixed_valid_and_invalid(self, client):
        valid = dict(_ISS_OMM)
        invalid = dict(_ISS_OMM)
        del invalid["MEAN_MOTION"]
        result = client._parse_gp_response([valid, invalid])
        assert len(result) == 1
        assert result[0].norad_id == 25544


# ---------------------------------------------------------------------------
# _reconstruct_objects (from cache)
# ---------------------------------------------------------------------------


class TestReconstructObjects:
    def test_valid(self, sample_object):
        result = _reconstruct_objects([sample_object.to_dict()])
        assert len(result) == 1
        assert result[0].name == "ISS (ZARYA)"
        assert result[0].epoch is not None

    def test_empty(self):
        assert _reconstruct_objects([]) == []
        assert _reconstruct_objects(None) == []

    def test_old_format_without_omm_skipped(self):
        """Cache entries from old TLE format (no 'omm' key) are gracefully skipped."""
        data = [
            {
                "name": "X",
                "norad_id": 1,
                "intl_designator": "",
                "object_type": "DEBRIS",
                "country": "",
                "tle_line1": "",
                "tle_line2": "",
                "epoch": "2024-01-01T00:00:00",
            }
        ]
        result = _reconstruct_objects(data)
        assert result == []


# ---------------------------------------------------------------------------
# Circuit breaker
# ---------------------------------------------------------------------------


class TestCircuitBreaker:
    """GH-469: circuit breaker state persisted in Redis (not instance-local)."""

    async def test_circuit_opens_after_consecutive_failures(self, client):
        """After CIRCUIT_BREAKER_THRESHOLD consecutive failures, requests should be short-circuited."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
        client._client = mock_httpx

        for _ in range(client._CIRCUIT_BREAKER_THRESHOLD):
            with (
                pytest.raises((httpx.ConnectError, RuntimeError)),
                patch("asyncio.sleep", new_callable=AsyncMock),
            ):
                await client._request("https://example.com")

        mock_httpx.get.reset_mock()
        with pytest.raises(RuntimeError, match="circuit breaker"):
            await client._request("https://example.com")
        mock_httpx.get.assert_not_awaited()

    async def test_circuit_state_persists_across_instances(self, client, cache):
        """Circuit breaker state in Redis survives client re-creation (GH-469 root cause)."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
        client._client = mock_httpx

        for _ in range(client._CIRCUIT_BREAKER_THRESHOLD):
            with (
                pytest.raises((httpx.ConnectError, RuntimeError)),
                patch("asyncio.sleep", new_callable=AsyncMock),
            ):
                await client._request("https://example.com")

        with patch("backend.shared.data_sources.spacetrack.get_settings") as ms:
            ms.return_value.spacetrack_user = "testuser"
            ms.return_value.spacetrack_password = "testpass"
            fresh_client = SpaceTrackClient(cache=cache)
        fresh_client._authenticated = True
        fresh_mock = AsyncMock(spec=httpx.AsyncClient)
        fresh_mock.is_closed = False
        fresh_client._client = fresh_mock

        with pytest.raises(RuntimeError, match="circuit breaker"):
            await fresh_client._request("https://example.com")
        fresh_mock.get.assert_not_awaited()

    async def test_circuit_closes_after_cooldown(self, client):
        """After cooldown (Redis TTL expiry), circuit should close and allow requests."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        client._client = mock_httpx

        mock_httpx.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
        for _ in range(client._CIRCUIT_BREAKER_THRESHOLD):
            with (
                pytest.raises((httpx.ConnectError, RuntimeError)),
                patch("asyncio.sleep", new_callable=AsyncMock),
            ):
                await client._request("https://example.com")

        raw_key = client._cache._make_key("health", "spacetrack")
        await client._cache._redis.delete(raw_key)

        mock_httpx.get = AsyncMock(return_value=_mock_response(200, json_data=[]))
        resp = await client._request("https://example.com")
        assert resp.status_code == 200

        state = await client._cache.get("health", "spacetrack_failures")
        assert state is not None and state["count"] == 0

    async def test_success_resets_failure_counter(self, client):
        """A successful request must reset the consecutive failure counter in Redis."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        client._client = mock_httpx

        mock_httpx.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
        with (
            pytest.raises((httpx.ConnectError, RuntimeError)),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            await client._request("https://example.com")
        state = await client._cache.get("health", "spacetrack_failures")
        assert state is not None and state["count"] > 0

        mock_httpx.get = AsyncMock(return_value=_mock_response(200, json_data=[]))
        await client._request("https://example.com")
        state = await client._cache.get("health", "spacetrack_failures")
        assert state is not None and state["count"] == 0


# ---------------------------------------------------------------------------
# Rate limiting (GH-470)
# ---------------------------------------------------------------------------


class TestRateLimiting:
    """GH-470: rate limiting for Space-Track API requests."""

    async def test_daily_counter_incremented(self, client):
        """Each request increments the daily counter in Redis."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx

        with patch("asyncio.sleep", new_callable=AsyncMock):
            await client._request("https://example.com")
            await client._request("https://example.com")

        today = datetime.now(UTC).strftime("%Y-%m-%d")
        daily_key = f"spacetrack:rate:daily:{today}"
        count = await client._cache._redis.get(daily_key)
        assert int(count) == 2

    async def test_daily_limit_reached_raises(self, client):
        """Requests are rejected when the daily limit is reached."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx

        # Set counter to the limit
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        daily_key = f"spacetrack:rate:daily:{today}"
        await client._cache._redis.set(daily_key, str(client._DAILY_REQUEST_LIMIT), ex=86400)

        with pytest.raises(RuntimeError, match="daily request limit reached"):
            await client._request("https://example.com")

    async def test_daily_warning_at_threshold(self, client, caplog):
        """A warning is logged when daily usage reaches 90%."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx

        # Set counter just below the warning threshold
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        daily_key = f"spacetrack:rate:daily:{today}"
        await client._cache._redis.set(
            daily_key, str(client._DAILY_WARNING_THRESHOLD - 1), ex=86400
        )

        import logging

        with caplog.at_level(logging.WARNING, logger="backend.shared.data_sources.spacetrack"):
            await client._request("https://example.com")

        assert any("daily quota approaching" in msg for msg in caplog.messages)

    async def test_min_interval_waits(self, client):
        """The rate limiter waits when the minimum interval has not elapsed."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx

        # Set last_request timestamp to "just now"
        last_key = "spacetrack:rate:last_request"
        await client._cache._redis.set(last_key, str(time.time()), ex=600)

        with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await client._request("https://example.com")
            # asyncio.sleep is also called by _check_rate_limit
            # Find the rate-limiter sleep call (duration > 100s)
            rate_limit_calls = [c for c in mock_sleep.call_args_list if c[0][0] > 100]
            assert len(rate_limit_calls) == 1
            sleep_duration = rate_limit_calls[0][0][0]
            assert sleep_duration > 200  # at least ~200s remaining

    async def test_min_interval_no_wait_if_elapsed(self, client):
        """No wait when the minimum interval has already elapsed."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx

        # Set last_request timestamp to well in the past (> 5 min ago)
        last_key = "spacetrack:rate:last_request"
        await client._cache._redis.set(last_key, str(time.time() - 400), ex=600)

        with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await client._request("https://example.com")
            # No rate-limiter sleep should occur (only allow retry sleeps < 10s)
            rate_limit_calls = [c for c in mock_sleep.call_args_list if c[0][0] > 10]
            assert len(rate_limit_calls) == 0

    async def test_rate_limit_redis_down_blocks(self, client):
        """If Redis is down, rate limiter blocks the request (fail-closed)."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get.return_value = _mock_response(200, json_data=[])
        client._client = mock_httpx

        # Make Redis incr raise an error
        from redis.exceptions import ConnectionError as RedisConnectionError

        original_incr = client._cache._redis.incr
        client._cache._redis.incr = AsyncMock(
            side_effect=RedisConnectionError("Connection refused")
        )

        with pytest.raises(RuntimeError, match="Redis unavailable"):
            await client._request("https://example.com")

        # HTTP request was never made
        mock_httpx.get.assert_not_awaited()

        # Restore
        client._cache._redis.incr = original_incr


# ---------------------------------------------------------------------------
# Rate limit detection (GH-518)
# ---------------------------------------------------------------------------


class TestRateLimitDetection:
    """GH-518: detect SpaceTrack rate limit (HTTP 500 + 'rate limit' in body)."""

    async def test_rate_limit_500_detected(self, client):
        """HTTP 500 with 'rate limit' in body raises RuntimeError and force-opens circuit."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(
            return_value=_mock_response(
                500,
                text="You have violated your query rate limit. Please try again later.",
            )
        )
        client._client = mock_httpx

        with pytest.raises(RuntimeError, match="SpaceTrack rate limit exceeded"):
            await client._request("https://example.com")

        # Circuit breaker must be force-opened in Redis
        health = await client._cache.get("health", "spacetrack")
        assert health is not None
        assert health["healthy"] is False
        assert health["error"] == "rate_limit_exceeded"

    async def test_rate_limit_no_retry(self, client):
        """Rate limit detection must NOT trigger any retry -- single call only."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(
            return_value=_mock_response(
                500,
                text="You have violated your query rate limit.",
            )
        )
        client._client = mock_httpx

        with pytest.raises(RuntimeError, match="SpaceTrack rate limit exceeded"):
            await client._request("https://example.com")

        # httpx.get must have been called exactly once (no retry)
        assert mock_httpx.get.await_count == 1

    async def test_regular_500_not_treated_as_rate_limit(self, client):
        """HTTP 500 without 'rate limit' in body keeps default behavior (raise_for_status)."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(return_value=_mock_response(500, text="Internal Server Error"))
        client._client = mock_httpx

        with pytest.raises(httpx.HTTPStatusError):
            await client._request("https://example.com")

        # Circuit breaker must NOT have been force-opened
        health = await client._cache.get("health", "spacetrack")
        assert health is None or health.get("error") != "rate_limit_exceeded"

    async def test_rate_limit_case_insensitive(self, client):
        """Detection is case-insensitive ('Rate Limit' should match too)."""
        client._authenticated = True
        mock_httpx = AsyncMock(spec=httpx.AsyncClient)
        mock_httpx.is_closed = False
        mock_httpx.get = AsyncMock(
            return_value=_mock_response(
                500,
                text="Rate Limit exceeded for your account",
            )
        )
        client._client = mock_httpx

        with pytest.raises(RuntimeError, match="SpaceTrack rate limit exceeded"):
            await client._request("https://example.com")

        health = await client._cache.get("health", "spacetrack")
        assert health is not None
        assert health["healthy"] is False


class TestObjectsToDataframe:
    def test_empty(self):
        assert len(objects_to_dataframe([])) == 0

    def test_with_objects(self, sample_object):
        df = objects_to_dataframe([sample_object])
        assert len(df) == 1
        assert df.iloc[0]["norad_id"] == 25544

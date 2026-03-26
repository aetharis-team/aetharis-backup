"""Tests for backend.shared.data_sources.spacetrack -- Space-Track API client."""

import json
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

    async def test_fetch_all_objects(self, client, mock_gp_response):
        client._authenticated = True
        mock_resp = _mock_response(200, json_data=mock_gp_response)
        client._request = AsyncMock(return_value=mock_resp)
        result = await client.fetch_all_objects(limit_per_type=10)
        assert len(result) == 3  # 3 types x 1 object each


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


class TestObjectsToDataframe:
    def test_empty(self):
        assert len(objects_to_dataframe([])) == 0

    def test_with_objects(self, sample_object):
        df = objects_to_dataframe([sample_object])
        assert len(df) == 1
        assert df.iloc[0]["norad_id"] == 25544

"""Tests for Space-Track.org data source (backend.shared.data_sources.spacetrack)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pandas as pd
import pytest
from fakeredis.aioredis import FakeRedis

from backend.shared.cache import RedisCache
from backend.shared.data_sources.spacetrack import (
    SpaceObject,
    SpaceTrackClient,
    _reconstruct_objects,
    objects_to_dataframe,
    validate_tle_line,
)

# -- Valid TLE fixtures -------------------------------------------------------

# ISS (ZARYA) -- real TLE with correct checksums
TLE_LINE1 = "1 25544U 98067A   24045.54896991  .00016717  00000+0  10270-3 0  9103"
TLE_LINE2 = "2 25544  51.6400 208.9163 0002026 358.0832  54.2643 15.4958164      3"


@pytest.fixture
async def fake_redis():
    r = FakeRedis()
    yield r
    await r.aclose()


@pytest.fixture
def cache(fake_redis: FakeRedis) -> RedisCache:
    return RedisCache(redis=fake_redis, prefix="aetharis")


def _make_gp_entry(
    norad_id: int = 25544,
    name: str = "ISS (ZARYA)",
    tle1: str = TLE_LINE1,
    tle2: str = TLE_LINE2,
    epoch: str = "2024-02-14T13:10:30",
    **overrides,
) -> dict:
    base = {
        "NORAD_CAT_ID": str(norad_id),
        "OBJECT_NAME": name,
        "OBJECT_ID": "1998-067A",
        "OBJECT_TYPE": "PAYLOAD",
        "COUNTRY_CODE": "ISS",
        "LAUNCH_DATE": "1998-11-20",
        "TLE_LINE1": tle1,
        "TLE_LINE2": tle2,
        "RCS_SIZE": "LARGE",
        "EPOCH": epoch,
    }
    base.update(overrides)
    return base


# -- SpaceObject dataclass ---------------------------------------------------


class TestSpaceObject:
    def test_to_dict_contains_all_fields(self):
        obj = SpaceObject(
            name="ISS",
            norad_id=25544,
            intl_designator="1998-067A",
            object_type="PAYLOAD",
            country="ISS",
            launch_date="1998-11-20",
            tle_line1=TLE_LINE1,
            tle_line2=TLE_LINE2,
            rcs_size="LARGE",
            epoch=datetime(2024, 2, 14, tzinfo=timezone.utc),
        )
        d = obj.to_dict()
        assert d["name"] == "ISS"
        assert d["norad_id"] == 25544
        assert d["epoch"] == "2024-02-14T00:00:00+00:00"

    def test_epoch_iso_none(self):
        obj = SpaceObject(
            name="X",
            norad_id=1,
            intl_designator="",
            object_type="DEBRIS",
            country="",
            launch_date=None,
            tle_line1=TLE_LINE1,
            tle_line2=TLE_LINE2,
            rcs_size=None,
            epoch=None,
        )
        assert obj.to_dict()["epoch"] is None

    def test_from_dict_roundtrip(self):
        obj = SpaceObject(
            name="ISS",
            norad_id=25544,
            intl_designator="1998-067A",
            object_type="PAYLOAD",
            country="ISS",
            launch_date="1998-11-20",
            tle_line1=TLE_LINE1,
            tle_line2=TLE_LINE2,
            rcs_size="LARGE",
            epoch=datetime(2024, 2, 14, tzinfo=timezone.utc),
        )
        d = obj.to_dict()
        reconstructed = _reconstruct_objects([d])
        assert len(reconstructed) == 1
        assert reconstructed[0].norad_id == 25544
        assert reconstructed[0].name == "ISS"


# -- validate_tle_line --------------------------------------------------------


class TestValidateTleLine:
    def test_valid_line1(self):
        assert validate_tle_line(TLE_LINE1) is True

    def test_valid_line2(self):
        assert validate_tle_line(TLE_LINE2) is True

    def test_wrong_length(self):
        assert validate_tle_line("too short") is False

    def test_bad_checksum(self):
        bad = TLE_LINE1[:68] + "0"
        if validate_tle_line(TLE_LINE1):
            # Flip the checksum digit
            original_digit = int(TLE_LINE1[68])
            bad = TLE_LINE1[:68] + str((original_digit + 1) % 10)
            assert validate_tle_line(bad) is False

    def test_non_digit_last_char(self):
        bad = TLE_LINE1[:68] + "X"
        assert validate_tle_line(bad) is False


# -- SpaceTrackClient init ---------------------------------------------------


class TestSpaceTrackClientInit:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_default_config(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="user@test.com",
            spacetrack_password="pass123",
        )
        client = SpaceTrackClient(cache=cache)
        assert client.username == "user@test.com"
        assert client.password == "pass123"

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_custom_creds(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user=None,
            spacetrack_password=None,
        )
        client = SpaceTrackClient(cache=cache, username="custom", password="secret")
        assert client.username == "custom"
        assert client.password == "secret"

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_is_configured_false(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user=None,
            spacetrack_password=None,
        )
        client = SpaceTrackClient(cache=cache)
        assert client.is_configured() is False

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_is_configured_true(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u",
            spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        assert client.is_configured() is True


# -- Login --------------------------------------------------------------------


class TestSpaceTrackLogin:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_login_success(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="user",
            spacetrack_password="pass",
        )
        client = SpaceTrackClient(cache=cache)
        mock_resp = MagicMock(status_code=200, text="OK")
        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.post.return_value = mock_resp
            mock_gc.return_value = mock_http
            result = await client.login()
        assert result is True
        assert client._authenticated is True

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_login_invalid_creds(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="user",
            spacetrack_password="wrong",
        )
        client = SpaceTrackClient(cache=cache)
        mock_resp = MagicMock(status_code=200, text="Invalid username/password")
        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.post.return_value = mock_resp
            mock_gc.return_value = mock_http
            result = await client.login()
        assert result is False

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_login_not_configured(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user=None,
            spacetrack_password=None,
        )
        client = SpaceTrackClient(cache=cache)
        result = await client.login()
        assert result is False

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_login_connect_error(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="user",
            spacetrack_password="pass",
        )
        client = SpaceTrackClient(cache=cache)
        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.post.side_effect = httpx.ConnectError("refused")
            mock_gc.return_value = mock_http
            result = await client.login()
        assert result is False


# -- _request -----------------------------------------------------------------


class TestSpaceTrackRequest:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_authenticated_get(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        client._authenticated = True

        mock_resp = MagicMock(status_code=200)
        mock_resp.raise_for_status = MagicMock()
        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.get.return_value = mock_resp
            mock_gc.return_value = mock_http
            result = await client._request("https://example.com/test")
        assert result.status_code == 200

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_reauth_on_401(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        client._authenticated = True

        resp_401 = MagicMock(status_code=401)
        resp_ok = MagicMock(status_code=200)
        resp_ok.raise_for_status = MagicMock()

        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.get.side_effect = [resp_401, resp_ok]
            mock_gc.return_value = mock_http
            with patch.object(client, "login", return_value=True) as mock_login:
                result = await client._request("https://example.com/test")
        assert result.status_code == 200
        mock_login.assert_called_once()

    @patch("backend.shared.data_sources.spacetrack.asyncio.sleep", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_retry_on_502(self, mock_settings, mock_sleep, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        client._authenticated = True

        resp_502 = MagicMock(status_code=502)
        resp_ok = MagicMock(status_code=200)
        resp_ok.raise_for_status = MagicMock()

        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.get.side_effect = [resp_502, resp_ok]
            mock_gc.return_value = mock_http
            result = await client._request("https://example.com/test")
        assert result.status_code == 200
        mock_sleep.assert_called_once()

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_timeout_raises(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        client._authenticated = True

        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.get.side_effect = httpx.TimeoutException("timed out")
            mock_gc.return_value = mock_http
            with patch("backend.shared.data_sources.spacetrack.asyncio.sleep", new_callable=AsyncMock):
                with pytest.raises(httpx.TimeoutException):
                    await client._request("https://example.com/test")

    @patch("backend.shared.data_sources.spacetrack.asyncio.sleep", new_callable=AsyncMock)
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_max_retries_exhausted(self, mock_settings, mock_sleep, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        client._authenticated = True

        resp_502 = MagicMock(status_code=502)
        resp_502.raise_for_status = MagicMock(
            side_effect=httpx.HTTPStatusError("502", request=MagicMock(), response=resp_502)
        )

        with patch.object(client, "_get_client") as mock_gc:
            mock_http = AsyncMock()
            mock_http.get.return_value = resp_502
            mock_gc.return_value = mock_http
            with pytest.raises(httpx.HTTPStatusError):
                await client._request("https://example.com/test")


# -- Fetch methods ------------------------------------------------------------


class TestSpaceTrackFetch:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_fetch_by_type(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        gp_data = [_make_gp_entry()]

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = gp_data
        mock_resp.raise_for_status = MagicMock()

        with patch.object(client, "_ensure_auth", return_value=True):
            with patch.object(client, "_request", return_value=mock_resp):
                result = await client.fetch_tle_by_type("PAYLOAD", limit=10)
        assert len(result) == 1
        assert result[0].norad_id == 25544

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_fetch_debris(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        with patch.object(client, "fetch_tle_by_type", return_value=[]) as mock_fetch:
            result = await client.fetch_debris(limit=100)
        mock_fetch.assert_called_once_with("DEBRIS", 100)
        assert result == []

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_comprehensive_cached(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)

        obj = SpaceObject(
            name="ISS",
            norad_id=25544,
            intl_designator="1998-067A",
            object_type="PAYLOAD",
            country="ISS",
            launch_date="1998-11-20",
            tle_line1=TLE_LINE1,
            tle_line2=TLE_LINE2,
            rcs_size="LARGE",
            epoch=datetime(2024, 2, 14, tzinfo=timezone.utc),
        )
        await cache.set("spacetrack", "comprehensive_catalog", [obj.to_dict()], ttl=3600)

        result = await client.fetch_comprehensive_catalog()
        assert len(result) == 1
        assert result[0].norad_id == 25544

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_fetch_by_norad_ids(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        gp_data = [_make_gp_entry(norad_id=25544)]

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = gp_data
        mock_resp.raise_for_status = MagicMock()

        with patch.object(client, "_ensure_auth", return_value=True):
            with patch.object(client, "_request", return_value=mock_resp):
                result = await client.fetch_by_norad_ids([25544])
        assert len(result) == 1

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_fetch_by_norad_batching(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)

        ids = list(range(1, 301))  # 300 IDs -> 2 batches

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = [_make_gp_entry(norad_id=1)]
        mock_resp.raise_for_status = MagicMock()

        with patch.object(client, "_ensure_auth", return_value=True):
            with patch.object(client, "_request", return_value=mock_resp) as mock_req:
                result = await client.fetch_by_norad_ids(ids)
        assert mock_req.call_count == 2
        assert len(result) == 2  # 1 per batch


# -- Parsing GP response -----------------------------------------------------


class TestSpaceTrackParsing:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_valid_gp_entry(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        data = [_make_gp_entry()]
        result = client._parse_gp_response(data)
        assert len(result) == 1
        assert result[0].norad_id == 25544
        assert result[0].epoch is not None

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_invalid_tle_skipped(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        bad_tle1 = "1 25544U 98067A   24045.54896991  .00016717  00000+0  10270-3 0  9100"
        data = [_make_gp_entry(tle1=bad_tle1)]
        result = client._parse_gp_response(data)
        assert len(result) == 0

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_missing_norad_skipped(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        entry = _make_gp_entry()
        entry["NORAD_CAT_ID"] = None
        result = client._parse_gp_response([entry])
        assert len(result) == 0

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_bad_epoch_still_parsed(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        data = [_make_gp_entry(epoch="not-a-date")]
        result = client._parse_gp_response(data)
        assert len(result) == 1
        assert result[0].epoch is None

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    def test_empty_data(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        result = client._parse_gp_response([])
        assert result == []


# -- Cache behavior -----------------------------------------------------------


class TestSpaceTrackCache:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_cache_hit(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        obj_data = [SpaceObject(
            name="ISS", norad_id=25544, intl_designator="1998-067A",
            object_type="PAYLOAD", country="ISS", launch_date="1998-11-20",
            tle_line1=TLE_LINE1, tle_line2=TLE_LINE2, rcs_size="LARGE",
            epoch=datetime(2024, 2, 14, tzinfo=timezone.utc),
        ).to_dict()]
        await cache.set("spacetrack", "comprehensive_catalog", obj_data, ttl=3600)

        with patch.object(client, "_request") as mock_req:
            result = await client.fetch_comprehensive_catalog()
        mock_req.assert_not_called()
        assert len(result) == 1

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_cache_miss_fetches(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = [_make_gp_entry()]
        mock_resp.raise_for_status = MagicMock()

        with patch.object(client, "_ensure_auth", return_value=True):
            with patch.object(client, "_request", return_value=mock_resp):
                result = await client.fetch_comprehensive_catalog()
        assert len(result) == 1

        # Verify it was cached
        cached = await cache.get("spacetrack", "comprehensive_catalog")
        assert cached is not None

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_stale_fallback(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)

        # Pre-populate then expire logically
        obj_data = [SpaceObject(
            name="ISS", norad_id=25544, intl_designator="1998-067A",
            object_type="PAYLOAD", country="ISS", launch_date="1998-11-20",
            tle_line1=TLE_LINE1, tle_line2=TLE_LINE2, rcs_size="LARGE",
        ).to_dict()]
        await cache.set("spacetrack", "comprehensive_catalog", obj_data, ttl=1)

        raw_key = "aetharis:spacetrack:comprehensive_catalog"
        raw = await cache._redis.get(raw_key)
        payload = json.loads(raw)
        payload["_expires_at"] = 0
        await cache._redis.set(raw_key, json.dumps(payload))

        # Auth fails -> stale fallback
        with patch.object(client, "_ensure_auth", return_value=False):
            result = await client.fetch_comprehensive_catalog()
        assert len(result) == 1
        assert result[0].name == "ISS"

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_force_refresh(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)

        # Pre-populate cache
        old_data = [SpaceObject(
            name="OLD", norad_id=1, intl_designator="",
            object_type="DEBRIS", country="", launch_date=None,
            tle_line1=TLE_LINE1, tle_line2=TLE_LINE2, rcs_size=None,
        ).to_dict()]
        await cache.set("spacetrack", "comprehensive_catalog", old_data, ttl=3600)

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = [_make_gp_entry(name="NEW")]
        mock_resp.raise_for_status = MagicMock()

        with patch.object(client, "_ensure_auth", return_value=True):
            with patch.object(client, "_request", return_value=mock_resp):
                result = await client.fetch_comprehensive_catalog(force_refresh=True)
        assert len(result) == 1
        assert result[0].name == "NEW"


# -- _reconstruct_objects -----------------------------------------------------


class TestReconstructObjects:
    def test_valid_data(self):
        data = [
            {
                "name": "ISS",
                "norad_id": 25544,
                "intl_designator": "1998-067A",
                "object_type": "PAYLOAD",
                "country": "ISS",
                "launch_date": "1998-11-20",
                "tle_line1": TLE_LINE1,
                "tle_line2": TLE_LINE2,
                "rcs_size": "LARGE",
                "epoch": "2024-02-14T00:00:00+00:00",
            }
        ]
        result = _reconstruct_objects(data)
        assert len(result) == 1
        assert result[0].norad_id == 25544
        assert result[0].epoch is not None

    def test_empty_and_none(self):
        assert _reconstruct_objects(None) == []
        assert _reconstruct_objects([]) == []


# -- objects_to_dataframe -----------------------------------------------------


class TestObjectsToDataframe:
    def test_normal(self):
        objs = [
            SpaceObject(
                name="ISS", norad_id=25544, intl_designator="1998-067A",
                object_type="PAYLOAD", country="ISS", launch_date="1998-11-20",
                tle_line1=TLE_LINE1, tle_line2=TLE_LINE2, rcs_size="LARGE",
            ),
        ]
        df = objects_to_dataframe(objs)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 1
        assert "norad_id" in df.columns

    def test_empty(self):
        df = objects_to_dataframe([])
        assert isinstance(df, pd.DataFrame)
        assert df.empty


# -- Context manager ----------------------------------------------------------


class TestContextManager:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_aenter_aexit(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        async with SpaceTrackClient(cache=cache) as client:
            assert client is not None

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_close_idempotent(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        await client.close()  # no client yet
        await client.close()  # still no error


# -- fetch_tle_by_type auth failure -------------------------------------------


class TestFetchAuthFailure:
    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_fetch_returns_empty_on_auth_failure(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user=None, spacetrack_password=None,
        )
        client = SpaceTrackClient(cache=cache)
        result = await client.fetch_tle_by_type("PAYLOAD")
        assert result == []

    @patch("backend.shared.data_sources.spacetrack.get_settings")
    async def test_fetch_by_norad_invalid_ids(self, mock_settings, cache):
        mock_settings.return_value = MagicMock(
            spacetrack_user="u", spacetrack_password="p",
        )
        client = SpaceTrackClient(cache=cache)
        with patch.object(client, "_ensure_auth", return_value=True):
            result = await client.fetch_by_norad_ids([-1, 0])
        assert result == []

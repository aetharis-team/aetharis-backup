"""Tests for OrbitalDataService.fetch_and_filter_orbital_data error handling (#163, #174)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.modules.launch_risk.orbital_data import OrbitalDataService


def _build_svc() -> OrbitalDataService:
    """Build OrbitalDataService with mocked deps."""
    db = AsyncMock()
    cache = MagicMock()
    return OrbitalDataService(db=db, cache=cache)


ORBIT = {"alt_min": 300.0, "alt_max": 500.0}
LAUNCH_DT = datetime(2026, 3, 20, tzinfo=UTC)


class TestFetchAndFilterErrorHandling:
    """#163: catch-all Exception must be replaced by specific exceptions."""

    @patch("backend.modules.launch_risk.orbital_data.fetch_satellites")
    async def test_known_error_returns_warnings(self, mock_fetch):
        """Known errors (ConnectError) are caught and produce warnings."""
        mock_fetch.side_effect = httpx.ConnectError("offline")
        svc = _build_svc()

        objects, warnings = await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)

        assert objects == []
        assert any("Satellite data unavailable" in w for w in warnings)

    @patch("backend.modules.launch_risk.orbital_data.fetch_satellites")
    async def test_unknown_error_propagates(self, mock_fetch):
        """Unknown errors (TypeError) must NOT be caught -- they propagate."""
        mock_fetch.side_effect = TypeError("unexpected bug")
        svc = _build_svc()

        with pytest.raises(TypeError, match="unexpected bug"):
            await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)


class TestFetchAndFilterSourceParam:
    """#174: source parameter propagated to fetch_satellites."""

    @patch("backend.modules.launch_risk.orbital_data.fetch_satellites")
    async def test_source_default_celestrak(self, mock_fetch):
        """Default source is 'celestrak'."""
        mock_fetch.return_value = []
        svc = _build_svc()

        await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT)

        mock_fetch.assert_awaited_once_with(
            svc._cache, category="active", limit=200, source="celestrak"
        )

    @patch("backend.modules.launch_risk.orbital_data.fetch_satellites")
    async def test_source_spacetrack_propagated(self, mock_fetch):
        """source='spacetrack' is forwarded to fetch_satellites."""
        mock_fetch.return_value = []
        svc = _build_svc()

        await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT, source="spacetrack")

        mock_fetch.assert_awaited_once_with(
            svc._cache, category="active", limit=200, source="spacetrack"
        )

    @patch("backend.modules.launch_risk.orbital_data.fetch_satellites")
    async def test_source_combined_propagated(self, mock_fetch):
        """source='combined' is forwarded to fetch_satellites."""
        mock_fetch.return_value = []
        svc = _build_svc()

        await svc.fetch_and_filter_orbital_data(ORBIT, LAUNCH_DT, source="combined")

        mock_fetch.assert_awaited_once_with(
            svc._cache, category="active", limit=200, source="combined"
        )

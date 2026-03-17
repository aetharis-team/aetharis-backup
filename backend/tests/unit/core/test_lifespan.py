"""Tests for application lifespan -- startup guards."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestLifespanLmsUnavailable:
    """F-229: app must start even when LMS is unreachable."""

    @pytest.mark.asyncio
    async def test_regression_F229_lifespan_lms_unavailable(self):
        """When lms.AsyncClient.__aenter__ raises, the app must still start
        with app.state.lms_client = None instead of crashing."""
        from backend.main import lifespan

        mock_app = MagicMock()
        mock_app.state = MagicMock()

        mock_settings = MagicMock(
            use_local_llm=True,
            llm_local_url="http://unreachable:1234",
            database_url="sqlite+aiosqlite:///:memory:",
            db_pool_size=1,
            db_max_overflow=0,
            debug=False,
            scheduler_enabled=False,
        )

        mock_engine = AsyncMock()
        mock_engine.dispose = AsyncMock()

        with (
            patch("backend.main.get_settings", return_value=mock_settings),
            patch(
                "backend.core.database.create_async_engine_from_url",
                return_value=mock_engine,
            ),
            patch(
                "backend.shared.formula_seed.seed_formulas", new_callable=AsyncMock, return_value=0
            ),
            patch(
                "lmstudio.AsyncClient.__aenter__",
                side_effect=ConnectionError("LMS unreachable"),
            ),
            patch(
                "backend.core.deps.get_cache",
                new_callable=AsyncMock,
                return_value=MagicMock(),
            ),
            patch(
                "backend.shared.data_sources.celestrak.fetch_all_categories",
                new_callable=AsyncMock,
                return_value=[],
            ),
        ):
            async with lifespan(mock_app):
                assert mock_app.state.lms_client is None


class TestLifespanTleWarmup:
    """Issue #129: TLE cache must be warmed at startup."""

    @pytest.mark.asyncio
    async def test_tle_warmup_success(self):
        """Startup seeds TLE cache via fetch_tle()."""
        from backend.main import lifespan

        mock_app = MagicMock()
        mock_app.state = MagicMock()

        mock_settings = MagicMock(
            use_local_llm=False,
            database_url="sqlite+aiosqlite:///:memory:",
            db_pool_size=1,
            db_max_overflow=0,
            debug=False,
            scheduler_enabled=False,
        )

        mock_engine = AsyncMock()
        mock_engine.dispose = AsyncMock()

        mock_cache = MagicMock()
        mock_fetch = AsyncMock(return_value=[MagicMock()] * 50)

        with (
            patch("backend.main.get_settings", return_value=mock_settings),
            patch(
                "backend.core.database.create_async_engine_from_url",
                return_value=mock_engine,
            ),
            patch(
                "backend.shared.formula_seed.seed_formulas", new_callable=AsyncMock, return_value=0
            ),
            patch(
                "backend.core.deps.get_cache",
                new_callable=AsyncMock,
                return_value=mock_cache,
            ),
            patch(
                "backend.shared.data_sources.celestrak.fetch_all_categories",
                mock_fetch,
            ),
        ):
            async with lifespan(mock_app):
                mock_fetch.assert_awaited_once_with(mock_cache)

    @pytest.mark.asyncio
    async def test_tle_warmup_failure_does_not_crash_startup(self):
        """When Celestrak is unreachable at startup, the app still starts."""
        from backend.main import lifespan

        mock_app = MagicMock()
        mock_app.state = MagicMock()

        mock_settings = MagicMock(
            use_local_llm=False,
            database_url="sqlite+aiosqlite:///:memory:",
            db_pool_size=1,
            db_max_overflow=0,
            debug=False,
            scheduler_enabled=False,
        )

        mock_engine = AsyncMock()
        mock_engine.dispose = AsyncMock()

        with (
            patch("backend.main.get_settings", return_value=mock_settings),
            patch(
                "backend.core.database.create_async_engine_from_url",
                return_value=mock_engine,
            ),
            patch(
                "backend.shared.formula_seed.seed_formulas", new_callable=AsyncMock, return_value=0
            ),
            patch(
                "backend.core.deps.get_cache",
                new_callable=AsyncMock,
                side_effect=ConnectionError("Redis unreachable"),
            ),
        ):
            async with lifespan(mock_app):
                pass  # App must start without crashing

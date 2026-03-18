"""Tests for application lifespan -- startup guards."""

from __future__ import annotations

from contextlib import ExitStack
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture
def mock_app():
    app = MagicMock()
    app.state = MagicMock()
    return app


@pytest.fixture
def mock_engine():
    engine = AsyncMock()
    engine.dispose = AsyncMock()
    return engine


@pytest.fixture
def base_settings():
    """Settings shared by all lifespan tests."""
    return MagicMock(
        database_url="sqlite+aiosqlite:///:memory:",
        db_pool_size=1,
        db_max_overflow=0,
        debug=False,
        scheduler_enabled=False,
    )


@pytest.fixture
def patch_core(mock_engine, base_settings):
    """Apply core patches (engine, settings, seed_formulas) for lifespan tests."""
    with ExitStack() as stack:
        stack.enter_context(patch("backend.main.get_settings", return_value=base_settings))
        stack.enter_context(
            patch(
                "backend.core.database.create_async_engine_from_url",
                return_value=mock_engine,
            )
        )
        stack.enter_context(
            patch(
                "backend.shared.formula_seed.seed_formulas",
                new_callable=AsyncMock,
                return_value=0,
            )
        )
        yield


class TestLifespanLmsUnavailable:
    """F-229: app must start even when LMS is unreachable."""

    @pytest.mark.asyncio
    async def test_regression_F229_lifespan_lms_unavailable(
        self, mock_app, mock_engine, base_settings, patch_core
    ):
        """When lms.AsyncClient.__aenter__ raises, the app must still start
        with app.state.lms_client = None instead of crashing."""
        from backend.main import lifespan

        base_settings.use_local_llm = True
        base_settings.llm_local_url = "http://unreachable:1234"

        with (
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

        mock_engine.dispose.assert_awaited_once()


class TestLifespanTleWarmup:
    """Issue #129: TLE cache must be warmed at startup."""

    @pytest.mark.asyncio
    async def test_tle_warmup_success(self, mock_app, mock_engine, base_settings, patch_core):
        """Startup seeds TLE cache via fetch_tle()."""
        from backend.main import lifespan

        base_settings.use_local_llm = False

        mock_cache = MagicMock()
        mock_fetch = AsyncMock(return_value=[MagicMock()] * 50)

        with (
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

        mock_engine.dispose.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_tle_warmup_failure_does_not_crash_startup(
        self, mock_app, mock_engine, base_settings, patch_core
    ):
        """When Celestrak is unreachable at startup, the app still starts."""
        from backend.main import lifespan

        base_settings.use_local_llm = False

        with patch(
            "backend.core.deps.get_cache",
            new_callable=AsyncMock,
            side_effect=ConnectionError("Redis unreachable"),
        ):
            async with lifespan(mock_app):
                pass

        mock_engine.dispose.assert_awaited_once()

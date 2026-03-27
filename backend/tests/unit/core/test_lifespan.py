"""Tests for application lifespan -- startup guards."""

from __future__ import annotations

from contextlib import ExitStack
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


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
def _patch_core(mock_engine, base_settings):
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
        self, mock_app, mock_engine, base_settings, _patch_core
    ):
        """When lms.AsyncClient.__aenter__ raises, the app must still start
        with app.state.lms_client = None instead of crashing."""
        from backend.main import lifespan

        base_settings.use_local_llm = True
        base_settings.llm_local_url = "http://unreachable:1234"
        base_settings.scheduler_enabled = False

        mock_seed = _patch_core  # noqa: F841 -- garde le context manager actif

        with (
            patch(
                "lmstudio.AsyncClient.__aenter__",
                side_effect=ConnectionError("LMS unreachable"),
            ),
            patch(
                "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
                new_callable=AsyncMock,
            ),
        ):
            async with lifespan(mock_app):
                # Vérifier que le client LMS est bien None après échec de connexion
                assert mock_app.state.lms_client is None

        # Vérifier le shutdown : engine disposé proprement
        mock_engine.dispose.assert_awaited_once()


class TestLifespanSatelliteBootstrap:
    """Issue #315: startup uses ensure_catalog_populated instead of Redis-only warmup."""

    @pytest.mark.asyncio
    async def test_bootstrap_called_at_startup(
        self, mock_app, mock_engine, base_settings, _patch_core
    ):
        """Startup calls ensure_catalog_populated via _startup_satellite_bootstrap."""
        from backend.main import lifespan

        base_settings.use_local_llm = False

        mock_ensure = AsyncMock()

        with patch(
            "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
            mock_ensure,
        ):
            async with lifespan(mock_app):
                # Vérifier que le bootstrap satellite a été appelé
                mock_ensure.assert_awaited_once()
                # Vérifier que le client LMS est bien None (use_local_llm=False)
                assert mock_app.state.lms_client is None

        # Vérifier le shutdown : engine disposé proprement
        mock_engine.dispose.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_bootstrap_failure_does_not_crash_startup(
        self, mock_app, mock_engine, base_settings, _patch_core
    ):
        """When ensure_catalog_populated raises, the app still starts."""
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

    @pytest.mark.asyncio
    async def test_bootstrap_db_error_does_not_crash_startup(
        self, mock_app, mock_engine, base_settings, _patch_core
    ):
        """When the DB session fails during bootstrap, the app still starts."""
        from backend.main import lifespan

        base_settings.use_local_llm = False

        mock_cache = MagicMock()
        mock_ensure = AsyncMock(side_effect=Exception("DB connection refused"))

        with (
            patch(
                "backend.core.deps.get_cache",
                new_callable=AsyncMock,
                return_value=mock_cache,
            ),
            patch(
                "backend.shared.data_sources.satellite_fetcher.ensure_catalog_populated",
                mock_ensure,
            ),
        ):
            async with lifespan(mock_app):
                pass

        mock_engine.dispose.assert_awaited_once()

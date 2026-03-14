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
            patch("sqlalchemy.ext.asyncio.async_sessionmaker"),
            patch(
                "lmstudio.AsyncClient.__aenter__",
                side_effect=ConnectionError("LMS unreachable"),
            ),
        ):
            async with lifespan(mock_app):
                assert mock_app.state.lms_client is None

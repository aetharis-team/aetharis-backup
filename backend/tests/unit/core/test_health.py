"""Tests for backend.core.health -- TDD: written before implementation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


class TestHealthService:
    """HealthService checks DB and Redis connectivity."""

    @pytest.mark.asyncio
    async def test_check_db_returns_true_on_success(self) -> None:
        from backend.core.health import HealthService

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        result = await HealthService.check_db(mock_session)
        assert result is True

    @pytest.mark.asyncio
    async def test_check_db_returns_false_on_failure(self) -> None:
        from backend.core.health import HealthService

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=Exception("connection refused"))
        result = await HealthService.check_db(mock_session)
        assert result is False

    @pytest.mark.asyncio
    async def test_check_redis_returns_true_on_success(self) -> None:
        from backend.core.health import HealthService

        with patch("backend.core.health.aioredis") as mock_aioredis:
            mock_redis = AsyncMock()
            mock_redis.ping = AsyncMock(return_value=True)
            mock_redis.aclose = AsyncMock()
            mock_aioredis.from_url = MagicMock(return_value=mock_redis)
            result = await HealthService.check_redis("redis://localhost:6379/0")
            assert result is True

    @pytest.mark.asyncio
    async def test_check_redis_returns_false_on_failure(self) -> None:
        from backend.core.health import HealthService

        with patch("backend.core.health.aioredis") as mock_aioredis:
            mock_aioredis.from_url = MagicMock(side_effect=Exception("connection refused"))
            result = await HealthService.check_redis("redis://localhost:6379/0")
            assert result is False

    @pytest.mark.asyncio
    async def test_readiness_ok_when_all_up(self) -> None:
        from backend.core.health import HealthService

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        with patch("backend.core.health.aioredis") as mock_aioredis:
            mock_redis = AsyncMock()
            mock_redis.ping = AsyncMock(return_value=True)
            mock_redis.aclose = AsyncMock()
            mock_aioredis.from_url = MagicMock(return_value=mock_redis)
            result = await HealthService.readiness(mock_session, "redis://localhost:6379/0")
            assert result["status"] == "ok"
            assert result["db"] is True
            assert result["redis"] is True

    @pytest.mark.asyncio
    async def test_readiness_contains_db_and_redis_booleans(self) -> None:
        from backend.core.health import HealthService

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=Exception("db down"))
        with patch("backend.core.health.aioredis") as mock_aioredis:
            mock_redis = AsyncMock()
            mock_redis.ping = AsyncMock(return_value=True)
            mock_redis.aclose = AsyncMock()
            mock_aioredis.from_url = MagicMock(return_value=mock_redis)
            result = await HealthService.readiness(mock_session, "redis://localhost:6379/0")
            assert "db" in result
            assert "redis" in result
            assert isinstance(result["db"], bool)
            assert isinstance(result["redis"], bool)


class TestHealthEndpoints:
    """Health probe HTTP endpoints."""

    def _make_app(self) -> FastAPI:
        from backend.main import create_app

        return create_app()

    def test_liveness_returns_200(self) -> None:
        client = TestClient(self._make_app())
        resp = client.get("/health/live")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_old_health_endpoint_removed(self) -> None:
        client = TestClient(self._make_app())
        resp = client.get("/health")
        assert resp.status_code == 404

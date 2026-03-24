"""Fixtures for Cosmic Queries module tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fakeredis.aioredis import FakeRedis

from backend.core.security import create_access_token
from backend.shared.cache import RedisCache

SECRET = "test-secret-key-at-least-32-chars!"


@pytest.fixture
def auth_headers(test_user):
    """Authorization headers with a valid JWT for test_user."""
    token = create_access_token(test_user.email, SECRET)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def mock_vizier_source():
    """Mock VizierSource for router-level tests."""
    vizier = AsyncMock()
    vizier.query_catalog = AsyncMock()
    vizier.query_multiple_catalogs = AsyncMock(return_value={})
    vizier.resolve_object_name = AsyncMock(return_value=None)
    return vizier


@pytest.fixture
def mock_llm_client():
    """Mock LLMClient for router-level tests."""
    llm = MagicMock()
    llm.is_available = True
    llm.get_status = AsyncMock(
        return_value={
            "available": True,
            "provider": "local",
            "model": "qwen2.5",
        }
    )
    return llm


@pytest.fixture
def cq_fake_redis():
    """FakeRedis for CQ module tests."""
    return FakeRedis()


@pytest.fixture
def cq_cache(cq_fake_redis):
    """RedisCache for CQ module tests."""
    return RedisCache(redis=cq_fake_redis, prefix="test")


@pytest.fixture
def mock_anomaly_factory():
    """Mock async factory that returns a pre-configured AnomalyService."""
    mock_svc = MagicMock()
    mock_svc.analyze_crossmatch_data.return_value = {"success": True, "anomalies": []}

    async def factory():
        return mock_svc

    factory.mock_service = mock_svc  # expose for assertions
    return factory

"""Tests for TokenRepository fail-closed behavior on Redis failure (INFRA-1).

When Redis is unavailable, security-critical operations must default to the
safe (restrictive) behavior rather than failing open.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from backend.api.v1.auth_repository import TokenRepository
from backend.shared.cache import RedisCache

pytestmark = pytest.mark.unit


@pytest.fixture
def broken_token_repo() -> TokenRepository:
    """TokenRepository backed by a RedisCache whose raw_* methods raise."""
    broken_redis = AsyncMock()
    err = RedisConnectionError("Connection refused")
    broken_redis.get = AsyncMock(side_effect=err)
    broken_redis.set = AsyncMock(side_effect=err)
    broken_redis.setex = AsyncMock(side_effect=err)
    broken_redis.delete = AsyncMock(side_effect=err)
    cache = RedisCache(redis=broken_redis, prefix="aetharis")
    return TokenRepository(cache=cache)


class TestTokenRepositoryFailClosed:
    """Security-critical operations must fail-closed when Redis is down."""

    async def test_is_jti_blacklisted_returns_true_on_redis_failure(
        self, broken_token_repo: TokenRepository
    ) -> None:
        """Fail-closed: treat token as revoked if we can't check blacklist."""
        result = await broken_token_repo.is_jti_blacklisted("abc123")
        assert result is True

    async def test_is_locked_out_returns_true_on_redis_failure(
        self, broken_token_repo: TokenRepository
    ) -> None:
        """Fail-closed: treat account as locked if we can't check lockout counter."""
        result = await broken_token_repo.is_locked_out("user@example.com")
        assert result is True

    async def test_record_failed_login_is_noop_on_redis_failure(
        self, broken_token_repo: TokenRepository
    ) -> None:
        """Best-effort: if we can't record the failure, log and continue."""
        # Must not raise
        await broken_token_repo.record_failed_login("user@example.com")

    async def test_clear_login_failures_is_noop_on_redis_failure(
        self, broken_token_repo: TokenRepository
    ) -> None:
        """Best-effort: if we can't clear failures, log and continue."""
        await broken_token_repo.clear_login_failures("user@example.com")

    async def test_blacklist_jti_logs_critical_on_redis_failure(
        self, broken_token_repo: TokenRepository, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Blacklisting must log CRITICAL when Redis is down (revoked token not recorded)."""
        with caplog.at_level("CRITICAL"):
            await broken_token_repo.blacklist_jti("abc123", ttl=3600)
        assert any("abc123" in record.message for record in caplog.records)

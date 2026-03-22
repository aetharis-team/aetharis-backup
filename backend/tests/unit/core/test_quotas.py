"""Tests for backend.core.quotas -- TDD: written before implementation."""

import jwt
import pytest

from backend.core.security import create_access_token, decode_token

pytestmark = pytest.mark.unit

SECRET = "test-secret-key-for-unit-tests-ok"


# -- JWT role tests -----------------------------------------------------------


class TestJWTRole:
    """JWT access token includes role claim."""

    def test_token_includes_role(self) -> None:
        token = create_access_token("user@example.com", SECRET, role="premium")
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        assert payload["role"] == "premium"

    def test_decode_returns_role(self) -> None:
        token = create_access_token("user@example.com", SECRET, role="admin")
        payload = decode_token(token, SECRET)
        assert payload["role"] == "admin"

    def test_role_absent_backward_compat(self) -> None:
        token = create_access_token("user@example.com", SECRET)
        payload = decode_token(token, SECRET)
        assert "role" not in payload

    def test_role_user(self) -> None:
        token = create_access_token("user@example.com", SECRET, role="user")
        payload = decode_token(token, SECRET)
        assert payload["role"] == "user"


# -- Quota config tests -------------------------------------------------------


class TestQuotaConfig:
    """TIER_QUOTAS configuration and helpers."""

    def test_three_roles_present(self) -> None:
        from backend.core.quotas import TIER_QUOTAS

        assert set(TIER_QUOTAS.keys()) == {"user", "premium", "admin"}

    def test_four_modules_per_role(self) -> None:
        from backend.core.quotas import TIER_QUOTAS

        for role, modules in TIER_QUOTAS.items():
            assert len(modules) == 4, f"Role '{role}' should have 4 modules"

    def test_user_free_modules_positive(self) -> None:
        from backend.core.quotas import TIER_QUOTAS

        user_cq = TIER_QUOTAS["user"]["cosmic_queries"]
        assert user_cq.daily_requests > 0
        assert user_cq.monthly_requests > 0

    def test_user_premium_modules_zero(self) -> None:
        from backend.core.quotas import TIER_QUOTAS

        assert TIER_QUOTAS["user"]["launch_risk"].daily_requests == 0
        assert TIER_QUOTAS["user"]["globe_3d"].daily_requests == 0

    def test_admin_unlimited(self) -> None:
        from backend.core.quotas import TIER_QUOTAS

        for module_config in TIER_QUOTAS["admin"].values():
            assert module_config.daily_requests == -1
            assert module_config.monthly_requests == -1

    def test_get_quota_valid(self) -> None:
        from backend.core.quotas import QuotaConfig, get_quota

        result = get_quota("user", "cosmic_queries")
        assert isinstance(result, QuotaConfig)

    def test_get_quota_invalid_role(self) -> None:
        from backend.core.quotas import get_quota

        assert get_quota("nonexistent", "cosmic_queries") is None

    def test_get_quota_invalid_module(self) -> None:
        from backend.core.quotas import get_quota

        assert get_quota("user", "nonexistent_module") is None


class TestResolveModuleFromPath:
    """resolve_module_from_path maps URL paths to module names."""

    def test_launch_risk(self) -> None:
        from backend.core.quotas import resolve_module_from_path

        assert resolve_module_from_path("/api/v1/modules/launch-risk/assess") == "launch_risk"

    def test_cosmic_queries(self) -> None:
        from backend.core.quotas import resolve_module_from_path

        assert resolve_module_from_path("/api/v1/modules/cosmic-queries/ask") == "cosmic_queries"

    def test_non_module_path(self) -> None:
        from backend.core.quotas import resolve_module_from_path

        assert resolve_module_from_path("/api/v1/auth/login") is None

    def test_auth_path(self) -> None:
        from backend.core.quotas import resolve_module_from_path

        assert resolve_module_from_path("/health") is None

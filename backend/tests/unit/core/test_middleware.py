"""Tests for backend.core.middleware -- TDD: written before implementation."""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.core.base_module import ModuleManifest, ModuleTier
from backend.core.correlation import correlation_id_var
from backend.core.middleware import (
    RequestLoggingMiddleware,
    TierEnforcementMiddleware,
    install_middleware,
)
from backend.core.security import create_access_token

pytestmark = pytest.mark.unit

SECRET = "test-secret-key-for-unit-tests-ok"


def _make_test_app() -> FastAPI:
    app = FastAPI()
    install_middleware(app, rate_limit_storage_uri="memory://")

    @app.get("/test")
    async def test_endpoint() -> dict:
        return {"ok": True}

    return app


def _make_mock_registry() -> MagicMock:
    """Create a mock registry with 2 free + 2 premium modules."""
    registry = MagicMock()

    modules: dict[str, tuple[ModuleTier, frozenset[str]]] = {
        "cosmic_queries": (ModuleTier.FREE, frozenset()),
        "discovery_engine": (ModuleTier.FREE, frozenset()),
        "launch_risk": (ModuleTier.PREMIUM, frozenset(["/sites", "/orbits", "/tle/categories"])),
        "globe_3d": (ModuleTier.PREMIUM, frozenset()),
    }

    def _get(name: str) -> MagicMock | None:
        if name not in modules:
            return None
        tier, public_eps = modules[name]
        mod = MagicMock()
        mod.manifest = ModuleManifest(
            name=name,
            display_name=name.replace("_", " ").title(),
            description=f"{name} module",
            version="1.0.0",
            tier=tier,
            public_endpoints=public_eps,
        )
        return mod

    registry.get = _get
    return registry


def _make_mock_usage_tracker(*, over_quota: bool = False) -> AsyncMock:
    tracker = AsyncMock()
    tracker.check_and_increment = AsyncMock(return_value=not over_quota)
    tracker.increment = AsyncMock()
    return tracker


def _make_tier_app(
    *,
    registry: MagicMock | None = None,
    usage_tracker: AsyncMock | None = None,
    api_key_resolver: object | None = None,
) -> FastAPI:
    """App with TierEnforcementMiddleware for testing."""
    app = FastAPI()
    reg = registry or _make_mock_registry()
    tracker = usage_tracker or _make_mock_usage_tracker()

    kwargs: dict = {
        "registry": reg,
        "secret_key": SECRET,
        "usage_tracker": tracker,
    }
    if api_key_resolver is not None:
        kwargs["api_key_resolver"] = api_key_resolver

    app.add_middleware(TierEnforcementMiddleware, **kwargs)

    @app.get("/api/v1/modules/cosmic-queries/ask")
    async def cosmic_ask() -> dict:
        return {"answer": "42"}

    @app.get("/api/v1/modules/launch-risk/assess")
    async def launch_assess() -> dict:
        return {"risk": "low"}

    @app.get("/api/v1/modules/launch-risk/sites")
    async def launch_sites() -> dict:
        return {"sites": []}

    @app.get("/api/v1/modules/launch-risk/sites/{name}")
    async def launch_site_detail(name: str) -> dict:
        return {"site": name}

    @app.get("/api/v1/modules/launch-risk/orbits")
    async def launch_orbits() -> dict:
        return {"orbits": []}

    @app.get("/api/v1/modules/launch-risk/tle/categories")
    async def tle_categories() -> dict:
        return {"categories": []}

    @app.get("/api/v1/modules/globe-3d/czml")
    async def globe_czml() -> dict:
        return {"czml": []}

    @app.get("/api/v1/auth/me")
    async def auth_me() -> dict:
        return {"email": "test@example.com"}

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


def _make_token(role: str) -> str:
    return create_access_token("user@example.com", SECRET, role=role)


class TestRequestIdMiddleware:
    """X-Request-ID header injection."""

    def test_response_has_request_id(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert "x-request-id" in resp.headers
        assert len(resp.headers["x-request-id"]) > 0

    def test_request_id_is_unique(self) -> None:
        client = TestClient(_make_test_app())
        r1 = client.get("/test")
        r2 = client.get("/test")
        assert r1.headers["x-request-id"] != r2.headers["x-request-id"]

    def test_preserves_client_request_id(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test", headers={"X-Request-ID": "my-custom-id"})
        assert resp.headers["x-request-id"] == "my-custom-id"

    def test_sets_correlation_id_contextvar(self) -> None:
        """RequestIdMiddleware must populate the correlation_id ContextVar."""
        captured: list[str | None] = []

        app = FastAPI()
        install_middleware(app)

        @app.get("/capture")
        async def capture_correlation() -> dict:
            captured.append(correlation_id_var.get())
            return {"ok": True}

        client = TestClient(app)
        client.get("/capture")
        assert captured[0] is not None
        assert len(captured[0]) > 0

    def test_contextvar_matches_response_header(self) -> None:
        """ContextVar value must match the X-Request-ID in the response."""
        captured: list[str | None] = []

        app = FastAPI()
        install_middleware(app)

        @app.get("/capture")
        async def capture_correlation() -> dict:
            captured.append(correlation_id_var.get())
            return {"ok": True}

        client = TestClient(app)
        resp = client.get("/capture")
        assert captured[0] == resp.headers["x-request-id"]


class TestRequestLoggingMiddleware:
    """Request/response logging middleware."""

    def _make_logging_app(self) -> FastAPI:
        app = FastAPI()
        app.add_middleware(RequestLoggingMiddleware)

        @app.get("/ok")
        async def ok_endpoint() -> dict:
            return {"status": "ok"}

        @app.post("/echo")
        async def echo_endpoint() -> dict:
            return {"echoed": True}

        @app.get("/error")
        async def error_endpoint() -> None:
            raise ValueError("boom")

        return app

    def test_logs_request_info(self, caplog: pytest.LogCaptureFixture) -> None:
        client = TestClient(self._make_logging_app(), raise_server_exceptions=False)
        with caplog.at_level(logging.INFO, logger="backend.core.middleware"):
            client.get("/ok")
        assert any("GET /ok" in r.message and "200" in r.message for r in caplog.records)

    def test_logs_duration_ms(self, caplog: pytest.LogCaptureFixture) -> None:
        client = TestClient(self._make_logging_app(), raise_server_exceptions=False)
        with caplog.at_level(logging.INFO, logger="backend.core.middleware"):
            client.get("/ok")
        assert any("ms" in r.message for r in caplog.records)

    def test_logs_post_request(self, caplog: pytest.LogCaptureFixture) -> None:
        client = TestClient(self._make_logging_app(), raise_server_exceptions=False)
        with caplog.at_level(logging.INFO, logger="backend.core.middleware"):
            client.post("/echo", json={"data": "test"})
        assert any("POST /echo" in r.message for r in caplog.records)

    def test_logs_error_responses(self, caplog: pytest.LogCaptureFixture) -> None:
        client = TestClient(self._make_logging_app(), raise_server_exceptions=False)
        with caplog.at_level(logging.INFO, logger="backend.core.middleware"):
            client.get("/error")
        assert any("500" in r.message for r in caplog.records)

    def test_skips_health_endpoints(self, caplog: pytest.LogCaptureFixture) -> None:
        app = FastAPI()
        app.add_middleware(RequestLoggingMiddleware)

        @app.get("/health/live")
        async def health() -> dict:
            return {"status": "ok"}

        client = TestClient(app)
        with caplog.at_level(logging.INFO, logger="backend.core.middleware"):
            client.get("/health/live")
        assert not any("/health/live" in r.message for r in caplog.records)


class TestSecurityHeaders:
    """Security headers middleware."""

    def test_x_content_type_options(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert resp.headers["x-content-type-options"] == "nosniff"

    def test_x_frame_options(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert resp.headers["x-frame-options"] == "DENY"

    def test_referrer_policy(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    def test_permissions_policy(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert "permissions-policy" in resp.headers


class TestHSTSHeader:
    """HSTS header present in production, absent in development."""

    def test_hsts_present_in_prod(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("SECRET_KEY", "prod-secret-not-default-value-long-enough")
        monkeypatch.setenv("COOKIE_SECURE", "true")
        from backend.core.config import get_settings

        get_settings.cache_clear()
        try:
            client = TestClient(_make_test_app())
            resp = client.get("/test")
            assert "strict-transport-security" in resp.headers
            assert "max-age=31536000" in resp.headers["strict-transport-security"]
        finally:
            get_settings.cache_clear()
            monkeypatch.delenv("APP_ENV")
            monkeypatch.delenv("SECRET_KEY")
            monkeypatch.delenv("COOKIE_SECURE")

    def test_hsts_absent_in_dev(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert "strict-transport-security" not in resp.headers


class TestCSPHeader:
    """Content-Security-Policy header is present with Cesium-safe values."""

    def test_csp_present(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        assert "content-security-policy" in resp.headers

    def test_csp_contains_blob_for_cesium(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        csp = resp.headers["content-security-policy"]
        assert "blob:" in csp

    def test_csp_no_unsafe_inline(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        csp = resp.headers["content-security-policy"]
        assert "unsafe-inline" not in csp

    def test_csp_fonts_self_hosted(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        csp = resp.headers["content-security-policy"]
        assert "fonts.googleapis.com" not in csp
        assert "fonts.gstatic.com" not in csp
        assert "font-src 'self'" in csp

    def test_csp_contains_wasm_unsafe_eval_for_aladin(self) -> None:
        """Aladin Lite WASM requires wasm-unsafe-eval in script-src."""
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        csp = resp.headers["content-security-policy"]
        assert "wasm-unsafe-eval" in csp

    def test_csp_contains_aladin_domains_in_connect_src(self) -> None:
        """Aladin Lite HiPS tiles require CDS domains in connect-src."""
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        csp = resp.headers["content-security-policy"]
        assert "alasky.cds.unistra.fr" in csp
        # Verify it's in connect-src specifically
        connect_src = [d for d in csp.split(";") if "connect-src" in d]
        assert len(connect_src) == 1
        assert "alasky.cds.unistra.fr" in connect_src[0]

    def test_csp_contains_aladin_domains_in_img_src(self) -> None:
        """Aladin Lite HiPS tiles also need CDS domains in img-src."""
        client = TestClient(_make_test_app())
        resp = client.get("/test")
        csp = resp.headers["content-security-policy"]
        img_src = [d for d in csp.split(";") if "img-src" in d]
        assert len(img_src) == 1
        assert "alasky.cds.unistra.fr" in img_src[0]


class TestCorsMiddleware:
    """CORS middleware is applied."""

    def test_cors_allows_configured_origin(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.options(
            "/test",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

    def test_cors_allows_patch_method(self) -> None:
        client = TestClient(_make_test_app())
        resp = client.options(
            "/test",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "PATCH",
            },
        )
        allowed = resp.headers.get("access-control-allow-methods", "")
        assert "PATCH" in allowed


# -- Tier enforcement middleware ----------------------------------------------


class TestTierEnforcementFreeModules:
    """Free modules accessible to all authenticated users."""

    def test_free_module_user_role_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_free_module_premium_role_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("premium")
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200


class TestTierEnforcementPremiumModules:
    """Premium modules blocked for free users."""

    def test_premium_module_user_role_403(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403
        assert "Premium subscription required" in resp.json()["detail"]

    def test_premium_module_premium_role_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("premium")
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_premium_module_admin_role_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("admin")
        resp = client.get(
            "/api/v1/modules/globe-3d/czml",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200


class TestTierEnforcementPublicEndpoints:
    """Public endpoints on premium modules accessible to all authenticated users."""

    def test_user_public_endpoint_sites_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/sites",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_user_public_endpoint_site_detail_200(self) -> None:
        """Prefix matching: /sites/{name} matches /sites public prefix."""
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/sites/kennedy",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_user_public_endpoint_orbits_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/orbits",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_user_public_endpoint_tle_categories_200(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/tle/categories",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_user_non_public_endpoint_still_403(self) -> None:
        """Non-public endpoints on premium modules still blocked for user role."""
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    def test_user_globe3d_no_public_endpoints_403(self) -> None:
        """Globe 3D has no public_endpoints, so all endpoints blocked for user role."""
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/globe-3d/czml",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    def test_public_endpoint_still_counts_quota(self) -> None:
        """Public endpoints still increment usage quota."""
        tracker = _make_mock_usage_tracker()
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("user")
        client.get(
            "/api/v1/modules/launch-risk/sites",
            headers={"Authorization": f"Bearer {token}"},
        )
        tracker.check_and_increment.assert_called_once()


class TestTierEnforcementPassthrough:
    """Non-module paths and unauthenticated requests pass through."""

    def test_non_module_path_passthrough(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 200

    def test_no_auth_premium_nonpublic_returns_401(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.get("/api/v1/modules/launch-risk/assess")
        assert resp.status_code == 401
        assert "Authentication required" in resp.json()["detail"]

    def test_invalid_token_premium_nonpublic_returns_401(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert resp.status_code == 401

    def test_no_auth_premium_public_passthrough(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.get("/api/v1/modules/launch-risk/sites")
        assert resp.status_code == 200

    def test_no_auth_free_module_passthrough(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.get("/api/v1/modules/cosmic-queries/ask")
        assert resp.status_code == 200

    def test_health_endpoint_passthrough(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.get("/health")
        assert resp.status_code == 200


class TestTierEnforcementQuotas:
    """Quota enforcement via middleware."""

    def test_quota_exceeded_429(self) -> None:
        tracker = _make_mock_usage_tracker(over_quota=True)
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 429
        assert "Quota exceeded" in resp.json()["detail"]

    def test_quota_within_limits_200(self) -> None:
        tracker = _make_mock_usage_tracker(over_quota=False)
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_admin_never_blocked_by_quota(self) -> None:
        tracker = _make_mock_usage_tracker(over_quota=True)
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("admin")
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        # Admin bypasses quota (check_quota returns True for admin in UsageTracker)
        # But our mock always returns False, so we need to adjust...
        # Actually the middleware should skip quota check for admins
        assert resp.status_code == 200


class TestTierEnforcementDetails:
    """403/429 response body and side effects."""

    def test_403_body_correct(self) -> None:
        client = TestClient(_make_tier_app())
        token = _make_token("user")
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"Authorization": f"Bearer {token}"},
        )
        body = resp.json()
        assert body["detail"] == "Premium subscription required"

    def test_tier_check_before_usage_increment(self) -> None:
        tracker = _make_mock_usage_tracker()
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("user")
        # Premium module blocked for free user -> no increment
        client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"Authorization": f"Bearer {token}"},
        )
        tracker.increment.assert_not_called()

    def test_usage_increment_on_valid_request(self) -> None:
        tracker = _make_mock_usage_tracker()
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("user")
        client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        tracker.check_and_increment.assert_called_once()

    def test_regression_F143_usage_tracks_by_user_id_not_email(self) -> None:
        """F-143: middleware must use user_id claim (UUID) for usage tracking,
        not sub (email). Admin dashboard and GDPR purge look up by UUID."""
        tracker = _make_mock_usage_tracker()
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        user_uuid = "550e8400-e29b-41d4-a716-446655440000"
        token = create_access_token("user@example.com", SECRET, role="user", user_id=user_uuid)
        client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"Authorization": f"Bearer {token}"},
        )
        call_args = tracker.check_and_increment.call_args
        assert call_args[0][0] == user_uuid

    def test_usage_not_incremented_on_403(self) -> None:
        tracker = _make_mock_usage_tracker()
        client = TestClient(_make_tier_app(usage_tracker=tracker))
        token = _make_token("user")
        client.get(
            "/api/v1/modules/globe-3d/czml",
            headers={"Authorization": f"Bearer {token}"},
        )
        tracker.check_and_increment.assert_not_called()

    def test_options_preflight_not_affected(self) -> None:
        client = TestClient(_make_tier_app())
        resp = client.options(
            "/api/v1/modules/launch-risk/assess",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        # OPTIONS should not be blocked by tier middleware
        assert resp.status_code != 403


# -- Rate limiting (SEC-2) ---------------------------------------------------


class TestRateLimitingStorage:
    """SEC-2: rate limiting must use Redis, not in-memory storage."""

    def test_rate_limiting_uses_redis_storage(self) -> None:
        """install_rate_limiting with Redis URI should use RedisStorage."""
        from limits.storage import RedisStorage

        from backend.core.middleware import install_rate_limiting

        app = FastAPI()
        install_rate_limiting(app, storage_uri="redis://localhost:6379/0")
        assert isinstance(app.state.limiter._storage, RedisStorage)

    def test_rate_limiting_memory_fallback_for_tests(self) -> None:
        """Explicit memory:// storage_uri should use MemoryStorage."""
        from limits.storage import MemoryStorage

        from backend.core.middleware import install_rate_limiting

        app = FastAPI()
        install_rate_limiting(app, storage_uri="memory://")
        assert isinstance(app.state.limiter._storage, MemoryStorage)

    def test_rate_limiting_default_uses_redis_in_production(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """In production, without explicit storage_uri, should use Redis."""
        from limits.storage import RedisStorage

        from backend.core.config import get_settings
        from backend.core.middleware import install_rate_limiting

        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("SECRET_KEY", "prod-secret-not-default-value-long-enough")
        monkeypatch.setenv("COOKIE_SECURE", "true")
        get_settings.cache_clear()
        try:
            app = FastAPI()
            install_rate_limiting(app)
            assert isinstance(app.state.limiter._storage, RedisStorage)
        finally:
            get_settings.cache_clear()
            monkeypatch.delenv("COOKIE_SECURE")

    def test_rate_limiting_uses_memory_in_dev(self) -> None:
        """In development mode, rate limiting uses in-memory storage (single worker)."""
        from limits.storage import MemoryStorage

        from backend.core.middleware import install_rate_limiting

        app = FastAPI()
        install_rate_limiting(app)  # app_env defaults to "development" -> memory
        assert isinstance(app.state.limiter._storage, MemoryStorage)

    def test_rate_limiting_uses_redis_in_staging(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """In staging/production, rate limiting uses Redis for cross-worker sharing."""
        from limits.storage import RedisStorage

        from backend.core.config import get_settings
        from backend.core.middleware import install_rate_limiting

        monkeypatch.setenv("APP_ENV", "staging")
        monkeypatch.setenv("SECRET_KEY", "staging-secret-not-default-value-long-enough")
        monkeypatch.setenv("COOKIE_SECURE", "true")
        get_settings.cache_clear()
        try:
            app = FastAPI()
            install_rate_limiting(app)
            assert isinstance(app.state.limiter._storage, RedisStorage)
        finally:
            get_settings.cache_clear()
            monkeypatch.delenv("COOKIE_SECURE")


class TestAuthEndpointRateLimits:
    """SEC-2: auth endpoints have stricter per-route rate limits."""

    def test_auth_login_has_rate_limit_dependency(self) -> None:
        """POST /auth/login should use RateLimitDep dependency."""
        from backend.api.v1.auth import _login_rate_limit
        from backend.core.middleware import RateLimitDep

        assert isinstance(_login_rate_limit, RateLimitDep)

    def test_auth_register_has_rate_limit_dependency(self) -> None:
        """POST /auth/register should use RateLimitDep dependency."""
        from backend.api.v1.auth import _register_rate_limit
        from backend.core.middleware import RateLimitDep

        assert isinstance(_register_rate_limit, RateLimitDep)


class TestRateLimitDepHttp:
    """HTTP-level test: RateLimitDep returns 429 with AetharisError format."""

    def test_rate_limit_dep_returns_429_with_body(self) -> None:
        from backend.core.exceptions import install_exception_handlers
        from backend.core.middleware import RateLimitDep, install_rate_limiting

        app = FastAPI()
        install_exception_handlers(app)
        install_rate_limiting(app, storage_uri="memory://")
        dep = RateLimitDep("1/minute")

        @app.get("/limited", dependencies=[Depends(dep)])
        async def limited() -> dict[str, bool]:
            return {"ok": True}

        client = TestClient(app, raise_server_exceptions=False)
        client.get("/limited")  # 1st: OK
        resp = client.get("/limited")  # 2nd: exceeds 1/minute
        assert resp.status_code == 429
        body = resp.json()
        assert body["detail"] == "Rate limit exceeded"


# -- _get_client_ip proxy trust (F-267) ---------------------------------------


class TestGetClientIpProxyTrust:
    """F-267: _get_client_ip must only trust X-Forwarded-For from trusted proxies."""

    def test_regression_F267_untrusted_proxy_ignores_forwarded_header(self) -> None:
        """Untrusted peer IP must not honour X-Forwarded-For."""
        from backend.core.middleware import _get_client_ip

        request = MagicMock()
        request.headers = {"x-forwarded-for": "1.2.3.4, 10.0.0.1"}
        request.client.host = "203.0.113.50"  # untrusted peer
        ip = _get_client_ip(request)
        assert ip == "203.0.113.50"

    def test_regression_F267_trusted_proxy_honours_forwarded_header(self) -> None:
        """Trusted peer IP (loopback) must honour X-Forwarded-For."""
        from backend.core.middleware import _get_client_ip

        request = MagicMock()
        request.headers = {"x-forwarded-for": "1.2.3.4, 127.0.0.1"}
        request.client.host = "127.0.0.1"
        ip = _get_client_ip(request)
        assert ip == "1.2.3.4"

    def test_regression_F267_no_forwarded_header_returns_peer(self) -> None:
        """No X-Forwarded-For header must return peer IP."""
        from backend.core.middleware import _get_client_ip

        request = MagicMock()
        request.headers = {}
        request.client.host = "10.0.0.5"
        ip = _get_client_ip(request)
        assert ip == "10.0.0.5"


# -- Debug router conditional mounting ----------------------------------------


class TestDebugRouterConditional:
    """Debug router should not be mounted in production."""

    def test_debug_router_mounted_in_development(self) -> None:
        from unittest.mock import patch

        with patch("backend.main.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(
                app_env="development",
                log_level="INFO",
                cors_origins=["http://localhost:5173"],
                scheduler_enabled=False,
                redis_url="redis://localhost:6379/0",
            )
            from backend.main import create_app

            app = create_app()
            routes = [r.path for r in app.routes if hasattr(r, "path")]
            assert any("/debug" in r for r in routes)

    def test_debug_router_not_mounted_in_production(self) -> None:
        from unittest.mock import patch

        with patch("backend.main.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(
                app_env="production",
                log_level="INFO",
                cors_origins=["https://aetharis.app"],
                scheduler_enabled=False,
                redis_url="redis://localhost:6379/0",
            )
            from backend.main import create_app

            app = create_app()
            routes = [r.path for r in app.routes if hasattr(r, "path")]
            assert not any("/debug" in r for r in routes)


# -- API key tier enforcement (F-316) -----------------------------------------


async def _mock_api_key_resolver(api_key: str) -> tuple[str, str] | None:
    """Test resolver: maps known API keys to (role, user_id)."""
    keys = {
        "user-api-key": ("user", "user-uuid-123"),
        "premium-api-key": ("premium", "premium-uuid-456"),
        "admin-api-key": ("admin", "admin-uuid-789"),
    }
    return keys.get(api_key)


class TestTierEnforcementApiKey:
    """F-316: X-API-Key auth must enforce tier and quota checks."""

    def test_regression_F316_api_key_user_premium_module_403(self) -> None:
        """API key user on premium module must get 403."""
        client = TestClient(_make_tier_app(api_key_resolver=_mock_api_key_resolver))
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"X-API-Key": "user-api-key"},
        )
        assert resp.status_code == 403
        assert "Premium subscription required" in resp.json()["detail"]

    def test_regression_F316_api_key_premium_user_passes(self) -> None:
        """API key premium user on premium module must get 200."""
        client = TestClient(_make_tier_app(api_key_resolver=_mock_api_key_resolver))
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"X-API-Key": "premium-api-key"},
        )
        assert resp.status_code == 200

    def test_regression_F316_api_key_enforces_quota(self) -> None:
        """API key auth must trigger quota check."""
        tracker = _make_mock_usage_tracker(over_quota=True)
        client = TestClient(
            _make_tier_app(
                usage_tracker=tracker,
                api_key_resolver=_mock_api_key_resolver,
            )
        )
        resp = client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"X-API-Key": "user-api-key"},
        )
        assert resp.status_code == 429
        assert "Quota exceeded" in resp.json()["detail"]

    def test_regression_F316_api_key_increments_usage(self) -> None:
        """API key auth must increment usage on allowed requests."""
        tracker = _make_mock_usage_tracker(over_quota=False)
        client = TestClient(
            _make_tier_app(
                usage_tracker=tracker,
                api_key_resolver=_mock_api_key_resolver,
            )
        )
        client.get(
            "/api/v1/modules/cosmic-queries/ask",
            headers={"X-API-Key": "user-api-key"},
        )
        tracker.check_and_increment.assert_called_once()

    def test_regression_F316_invalid_api_key_returns_401(self) -> None:
        """Invalid API key on premium non-public endpoint returns 401."""
        client = TestClient(_make_tier_app(api_key_resolver=_mock_api_key_resolver))
        resp = client.get(
            "/api/v1/modules/launch-risk/assess",
            headers={"X-API-Key": "invalid-key"},
        )
        assert resp.status_code == 401


# -- _resolve_api_key_for_tier logging (issue #382) ---------------------------


class TestResolveApiKeyForTierLogging:
    """Issue #382: DB errors must be logged at WARNING with exc_info."""

    @pytest.mark.anyio
    async def test_db_error_logs_warning_not_debug(self, caplog: pytest.LogCaptureFixture) -> None:
        """SQLAlchemy errors must produce a WARNING log, not DEBUG."""
        from unittest.mock import patch

        from backend.core.middleware import _resolve_api_key_for_tier

        with (
            caplog.at_level(logging.WARNING, logger="backend.core.middleware"),
            patch("backend.core.deps._get_engine", side_effect=OSError("conn refused")),
        ):
            result = await _resolve_api_key_for_tier("test-key")

        assert result is None
        warning_records = [
            r
            for r in caplog.records
            if r.levelno == logging.WARNING and "API key resolution failed" in r.message
        ]
        assert len(warning_records) == 1
        assert "key_hash_prefix=" in warning_records[0].message

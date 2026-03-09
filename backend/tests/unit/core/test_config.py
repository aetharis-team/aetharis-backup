"""Tests for backend.core.config -- TDD: written before implementation."""

import pytest

from backend.core.config import Settings


class TestSettingsDefaults:
    """Settings should have sensible defaults without any env vars."""

    def test_app_env_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.app_env == "development"

    def test_debug_default_false(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.debug is False

    def test_log_level_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.log_level == "INFO"

    def test_secret_key_required(self) -> None:
        """SECRET_KEY has a default for dev but should be overridable."""
        settings = Settings(_env_file=None)
        assert settings.secret_key is not None
        assert len(settings.secret_key) > 0


class TestDatabaseConfig:
    """Database configuration from DATABASE_URL env var."""

    def test_database_url_default(self) -> None:
        settings = Settings(_env_file=None)
        assert "postgresql+asyncpg" in settings.database_url
        assert "aetharis" in settings.database_url

    def test_database_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@db:5432/mydb")
        settings = Settings(_env_file=None)
        assert settings.database_url == "postgresql+asyncpg://user:pass@db:5432/mydb"

    def test_regression_issue23b_pool_size_default(self) -> None:
        """db_pool_size must default to 5 (ISSUE-23-B)."""
        settings = Settings(_env_file=None)
        assert settings.db_pool_size == 5

    def test_regression_issue23b_max_overflow_default(self) -> None:
        """db_max_overflow must default to 10 (ISSUE-23-B)."""
        settings = Settings(_env_file=None)
        assert settings.db_max_overflow == 10

    def test_regression_issue23b_pool_size_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """db_pool_size must be overridable via env var DB_POOL_SIZE."""
        monkeypatch.setenv("DB_POOL_SIZE", "20")
        settings = Settings(_env_file=None)
        assert settings.db_pool_size == 20

    def test_regression_issue23b_max_overflow_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """db_max_overflow must be overridable via env var DB_MAX_OVERFLOW."""
        monkeypatch.setenv("DB_MAX_OVERFLOW", "30")
        settings = Settings(_env_file=None)
        assert settings.db_max_overflow == 30


class TestRedisConfig:
    """Redis configuration from REDIS_URL env var."""

    def test_redis_url_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.redis_url == "redis://localhost:6379/0"

    def test_redis_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("REDIS_URL", "redis://redis-host:6380/1")
        settings = Settings(_env_file=None)
        assert settings.redis_url == "redis://redis-host:6380/1"


class TestCorsConfig:
    """CORS origins from env var."""

    def test_cors_origins_default(self) -> None:
        settings = Settings(_env_file=None)
        assert isinstance(settings.cors_origins, list)
        assert len(settings.cors_origins) > 0

    def test_cors_origins_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("CORS_ORIGINS_STR", "http://localhost:3000,http://example.com")
        settings = Settings(_env_file=None)
        assert "http://localhost:3000" in settings.cors_origins
        assert "http://example.com" in settings.cors_origins


class TestAuthConfig:
    """Auth-related settings."""

    def test_refresh_token_expire_days_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.refresh_token_expire_days == 7

    def test_token_expire_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "14")
        settings = Settings(_env_file=None)
        assert settings.refresh_token_expire_days == 14


class TestExternalApiConfig:
    """External API configuration (SpaceTrack, LLM)."""

    def test_spacetrack_not_configured_by_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.spacetrack_user is None
        assert settings.spacetrack_password is None

    def test_spacetrack_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SPACETRACK_USER", "myuser")
        monkeypatch.setenv("SPACETRACK_PASSWORD", "mypass")
        settings = Settings(_env_file=None)
        assert settings.spacetrack_user == "myuser"
        assert settings.spacetrack_password == "mypass"

    def test_is_spacetrack_configured(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SPACETRACK_USER", "u")
        monkeypatch.setenv("SPACETRACK_PASSWORD", "p")
        settings = Settings(_env_file=None)
        assert settings.is_spacetrack_configured is True

    def test_is_spacetrack_not_configured(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.is_spacetrack_configured is False

    def test_external_api_timeout_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.external_api_timeout == 120

    def test_use_local_llm_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.use_local_llm is True

    def test_llm_local_url_default(self) -> None:
        settings = Settings(_env_file=None)
        assert "1234" in settings.llm_local_url
        assert settings.llm_local_url.startswith("ws://")


class TestRateLimitConfig:
    """Rate limit configuration defaults."""

    def test_rate_limit_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.rate_limit_default == "100/minute"

    def test_rate_limit_application(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.rate_limit_application == "5000/hour"

    def test_rate_limit_custom(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("RATE_LIMIT_DEFAULT", "200/minute")
        monkeypatch.setenv("RATE_LIMIT_APPLICATION", "10000/hour")
        settings = Settings(_env_file=None)
        assert settings.rate_limit_default == "200/minute"
        assert settings.rate_limit_application == "10000/hour"


class TestSecretKeyValidation:
    """Secret key must be changed from default in production."""

    def test_default_secret_key_ok_in_dev(self) -> None:
        settings = Settings(_env_file=None, app_env="development")
        assert settings.secret_key == "dev-secret-change-in-production"

    def test_default_secret_key_rejected_in_prod(self) -> None:
        with pytest.raises(ValueError):
            Settings(_env_file=None, app_env="production")

    def test_custom_secret_key_ok_in_prod(self) -> None:
        settings = Settings(
            _env_file=None,
            app_env="production",
            secret_key="a-real-production-secret-key-that-is-long-enough",
            cookie_secure=True,
        )
        assert settings.secret_key == "a-real-production-secret-key-that-is-long-enough"


class TestCorsProductionValidation:
    """SEC-5: wildcard CORS must be rejected in production."""

    def test_cors_wildcard_rejected_in_production(self) -> None:
        with pytest.raises(ValueError, match=r"[Ww]ildcard"):
            Settings(
                _env_file=None,
                app_env="production",
                secret_key="a-real-production-secret-key-that-is-long-enough",
                cookie_secure=True,
                cors_origins_str="*",
            )

    def test_cors_specific_origins_accepted_in_production(self) -> None:
        settings = Settings(
            _env_file=None,
            app_env="production",
            secret_key="a-real-production-secret-key-that-is-long-enough",
            cookie_secure=True,
            cors_origins_str="https://aetharis.app,https://www.aetharis.app",
        )
        assert "https://aetharis.app" in settings.cors_origins

    def test_cors_wildcard_ok_in_development(self) -> None:
        settings = Settings(_env_file=None, cors_origins_str="*")
        assert "*" in settings.cors_origins


class TestSettingsGetFunction:
    """get_settings() should return a cached singleton."""

    def test_get_settings_returns_settings(self) -> None:
        from backend.core.config import get_settings

        settings = get_settings()
        assert isinstance(settings, Settings)

    def test_get_settings_cached(self) -> None:
        from backend.core.config import get_settings

        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

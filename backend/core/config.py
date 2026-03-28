"""Centralized configuration using Pydantic Settings v2."""

import logging
from functools import lru_cache
from typing import Literal

from pydantic import computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Security
    secret_key: str = "dev-secret-change-in-production-ok"
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False  # True in production (behind TLS)
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Database
    database_url: str = "postgresql+asyncpg://aetharis:aetharis@localhost:5432/aetharis"
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # CORS (comma-separated string in env, exposed as list via computed field)
    cors_origins_str: str = "http://localhost:5173"

    # External APIs
    spacetrack_user: str | None = None
    spacetrack_password: str | None = None
    spacetrack_base_url: str = "https://www.space-track.org"
    celestrak_base_url: str = "https://celestrak.org/NORAD/elements/gp.php"
    celestrak_proxy_url: str | None = None
    external_api_timeout: int = 120

    # Trusted proxies (CIDR list for X-Forwarded-For validation)
    trusted_proxies: list[str] = ["127.0.0.0/8", "::1/128"]

    # Rate limiting
    rate_limit_default: str = "100/minute"
    rate_limit_application: str = "5000/hour"
    rate_limit_auth_login: str = "15/minute"
    rate_limit_auth_register: str = "3/minute"

    # CelesTrak bandwidth monitoring (Mo/day)
    celestrak_bw_warn_mb: int = 80
    celestrak_bw_error_mb: int = 95

    # CelesTrak rate limiting
    celestrak_cache_ttl: int = 21600  # 6h data cache
    celestrak_cooldown_ttl: int = 7200  # 2h min between HTTP requests per category
    celestrak_health_check_ttl: int = 1800  # 30 min health check cache
    celestrak_admin_trigger_cooldown: int = 1800  # 30 min between admin triggers

    # Scheduler
    scheduler_enabled: bool = True
    satellite_sync_interval_hours: int = 2

    # CZML Precomputation
    czml_precompute_categories_str: str = (
        "stations,active,starlink,oneweb,visual,weather,noaa,gps-ops,galileo,debris"
    )
    czml_precompute_propagation_minutes: int = 120

    # History
    history_max_active_entries: int = 50

    # LLM
    use_local_llm: bool = True
    llm_local_url: str = "localhost:1234"
    llm_local_model: str = "zai-org/glm-4.7-flash"
    llm_timeout: int = 60

    @model_validator(mode="after")
    def validate_secret_key(self) -> "Settings":
        if self.app_env == "production":
            if self.secret_key == "dev-secret-change-in-production-ok":
                raise ValueError("Secret key must be changed in production")
            if len(self.secret_key) < 32:
                raise ValueError("Secret key must be at least 32 characters in production")
        elif self.app_env not in ("development", "test"):
            if self.secret_key == "dev-secret-change-in-production-ok":
                raise ValueError(f"Secret key must be changed in {self.app_env} environment")
        return self

    @model_validator(mode="after")
    def validate_database_url(self) -> "Settings":
        """Warn if default database_url with plaintext credentials is used in production."""
        if (
            self.app_env == "production"
            and self.database_url
            == "postgresql+asyncpg://aetharis:aetharis@localhost:5432/aetharis"
        ):
            logging.getLogger(__name__).warning(
                "SECURITY: default database_url with plaintext credentials in production"
            )
        return self

    @model_validator(mode="after")
    def validate_cookie_secure(self) -> "Settings":
        """SEC-2: enforce cookie_secure=True in non-dev environments."""
        if self.app_env not in ("development", "test") and not self.cookie_secure:
            raise ValueError("cookie_secure must be True in non-dev environments (behind TLS)")
        return self

    @model_validator(mode="after")
    def validate_bandwidth_thresholds(self) -> "Settings":
        """Ensure warning threshold is below error threshold."""
        if self.celestrak_bw_warn_mb >= self.celestrak_bw_error_mb:
            raise ValueError(
                f"celestrak_bw_warn_mb ({self.celestrak_bw_warn_mb}) must be less than celestrak_bw_error_mb ({self.celestrak_bw_error_mb})"
            )
        return self

    @model_validator(mode="after")
    def validate_cors_origins(self) -> "Settings":
        """SEC-5: reject wildcard CORS in production."""
        if self.app_env == "production" and "*" in self.cors_origins_str:
            raise ValueError("Wildcard CORS origin (*) is not allowed in production")
        return self

    @computed_field  # type: ignore[prop-decorator]  # Pydantic v2 @computed_field incompatible with mypy prop-decorator check
    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_str.split(",") if o.strip()]

    @computed_field  # type: ignore[prop-decorator]  # Pydantic v2 @computed_field incompatible with mypy prop-decorator check
    @property
    def czml_precompute_categories(self) -> set[str]:
        return {c.strip() for c in self.czml_precompute_categories_str.split(",") if c.strip()}

    @computed_field  # type: ignore[prop-decorator]  # Pydantic v2 @computed_field incompatible with mypy prop-decorator check
    @property
    def is_spacetrack_configured(self) -> bool:
        return bool(self.spacetrack_user and self.spacetrack_password)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

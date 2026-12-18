"""Application configuration.

This is the only module that reads environment variables. Everything else receives a
:class:`Settings` instance, which makes configuration explicit at call sites and lets
tests substitute values without touching the process environment.

Configuration is validated at construction. An invalid database URL or an insecure
production setting fails at startup rather than at the first request that happens to need
it: a process that refuses to boot is far easier to diagnose than one that serves traffic
and then fails intermittently.
"""

from __future__ import annotations

import logging
from enum import StrEnum
from functools import lru_cache
from typing import Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Not a credential: a sentinel whose only purpose is to be detected and rejected in
# production. See _enforce_production_safety below.
DEVELOPMENT_SECRET_KEY = "dev-insecure-change-me"  # noqa: S105
MINIMUM_PRODUCTION_SECRET_LENGTH = 32


class AppEnv(StrEnum):
    """Deployment environment."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class LogFormat(StrEnum):
    """Log rendering format.

    ``AUTO`` resolves to human-readable console output in development and JSON everywhere
    else, which is what you want in both cases without having to remember to set it.
    """

    JSON = "json"
    CONSOLE = "console"
    AUTO = "auto"


class Settings(BaseSettings):
    """Validated application settings, read from the environment and ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="EDITH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application --------------------------------------------------------
    app_name: str = "E.D.I.T.H."
    app_version: str = "0.1.0"
    app_env: AppEnv = AppEnv.DEVELOPMENT
    debug: bool = False

    # --- Logging ------------------------------------------------------------
    log_level: str = "INFO"
    log_format: LogFormat = LogFormat.AUTO

    # --- HTTP ---------------------------------------------------------------
    api_host: str = "0.0.0.0"  # noqa: S104 - containers must bind all interfaces
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = ""

    # --- Security -----------------------------------------------------------
    secret_key: str = DEVELOPMENT_SECRET_KEY

    # --- PostgreSQL ---------------------------------------------------------
    database_url: str = "postgresql+asyncpg://edith:edith@localhost:5432/edith"
    database_pool_size: int = Field(default=10, ge=1)
    database_max_overflow: int = Field(default=5, ge=0)
    database_pool_timeout_seconds: float = Field(default=10.0, gt=0)
    database_command_timeout_seconds: float = Field(default=30.0, gt=0)
    database_echo: bool = False

    # --- Redis --------------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"
    redis_timeout_seconds: float = Field(default=5.0, gt=0)
    redis_max_connections: int = Field(default=20, ge=1)

    # --- Health -------------------------------------------------------------
    health_check_timeout_seconds: float = Field(default=3.0, gt=0)

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in logging.getLevelNamesMapping():
            raise ValueError(f"Unknown log level: {value!r}")
        return normalized

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        """Require the asyncpg driver.

        A psycopg URL would appear to work until the first query blocked the event loop, so
        the mistake is rejected where it is cheap to spot.
        """
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError(
                "database_url must use the asyncpg driver, "
                "for example postgresql+asyncpg://user:pass@host:5432/db"
            )
        return value

    @field_validator("redis_url")
    @classmethod
    def _validate_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://", "unix://")):
            raise ValueError("redis_url must start with redis://, rediss:// or unix://")
        return value

    @field_validator("api_v1_prefix")
    @classmethod
    def _validate_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value.endswith("/"):
            raise ValueError("api_v1_prefix must start with '/' and must not end with '/'")
        return value

    @model_validator(mode="after")
    def _enforce_production_safety(self) -> Self:
        """Refuse to start in production with development defaults.

        These are the settings that are harmless locally and dangerous in production, so
        the check lives here rather than in a deployment checklist nobody reads.
        """
        if self.app_env is not AppEnv.PRODUCTION:
            return self

        problems: list[str] = []
        if self.secret_key == DEVELOPMENT_SECRET_KEY:
            problems.append("secret_key is still the development placeholder")
        if len(self.secret_key) < MINIMUM_PRODUCTION_SECRET_LENGTH:
            problems.append(
                f"secret_key must be at least {MINIMUM_PRODUCTION_SECRET_LENGTH} characters"
            )
        if self.debug:
            problems.append("debug must be disabled")
        if "localhost" in self.database_url or "127.0.0.1" in self.database_url:
            problems.append("database_url points at localhost")

        if problems:
            raise ValueError("Invalid production configuration: " + "; ".join(problems))
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.PRODUCTION

    @property
    def is_development(self) -> bool:
        return self.app_env is AppEnv.DEVELOPMENT

    @property
    def docs_enabled(self) -> bool:
        """Interactive API documentation is served outside production only."""
        return not self.is_production

    @property
    def resolved_log_format(self) -> LogFormat:
        if self.log_format is not LogFormat.AUTO:
            return self.log_format
        return LogFormat.CONSOLE if self.is_development else LogFormat.JSON

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse the comma-separated origin list.

        A plain comma-separated string keeps ``.env`` readable; pydantic's default list
        parsing would demand JSON here, and an empty value would fail to parse at all.
        """
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance.

    Cached because reading and validating the environment on every request is pointless
    work, and because every component must observe the same configuration. Tests construct
    :class:`Settings` directly instead of calling this.
    """
    return Settings()

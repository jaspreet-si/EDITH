"""Configuration validation.

These assertions encode the settings mistakes that are cheap to make and expensive to
discover at runtime: the wrong database driver, a development secret in production, a
malformed URL.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError as PydanticValidationError

from apps.api.app.config.settings import (
    DEVELOPMENT_SECRET_KEY,
    AppEnv,
    LogFormat,
    Settings,
)
from tests.conftest import build_settings


class TestDatabaseUrlValidation:
    def test_accepts_asyncpg_driver(self) -> None:
        settings = build_settings(database_url="postgresql+asyncpg://u:p@host:5432/db")
        assert settings.database_url.startswith("postgresql+asyncpg://")

    @pytest.mark.parametrize(
        "url",
        [
            "postgresql://user:pass@host:5432/db",
            "postgresql+psycopg://user:pass@host:5432/db",
            "mysql+aiomysql://user:pass@host:3306/db",
            "not-a-url",
        ],
    )
    def test_rejects_non_asyncpg_drivers(self, url: str) -> None:
        """A sync driver would block the event loop on every query."""
        with pytest.raises(PydanticValidationError, match="asyncpg"):
            build_settings(database_url=url)


class TestRedisUrlValidation:
    @pytest.mark.parametrize("url", ["redis://host:6379/0", "rediss://host:6379/0"])
    def test_accepts_redis_schemes(self, url: str) -> None:
        assert build_settings(redis_url=url).redis_url == url

    def test_rejects_unknown_scheme(self) -> None:
        with pytest.raises(PydanticValidationError, match="redis://"):
            build_settings(redis_url="http://host:6379")


class TestLogLevelValidation:
    def test_normalizes_case(self) -> None:
        assert build_settings(log_level="debug").log_level == "DEBUG"

    def test_rejects_unknown_level(self) -> None:
        with pytest.raises(PydanticValidationError, match="Unknown log level"):
            build_settings(log_level="CHATTY")


class TestApiPrefixValidation:
    def test_rejects_missing_leading_slash(self) -> None:
        with pytest.raises(PydanticValidationError):
            build_settings(api_v1_prefix="api/v1")

    def test_rejects_trailing_slash(self) -> None:
        """A trailing slash would produce '/api/v1//meta' once a router is mounted."""
        with pytest.raises(PydanticValidationError):
            build_settings(api_v1_prefix="/api/v1/")


class TestProductionSafety:
    def _production(self, **overrides: object) -> Settings:
        values: dict[str, object] = {
            "app_env": AppEnv.PRODUCTION,
            "debug": False,
            "secret_key": "x" * 48,
            "database_url": "postgresql+asyncpg://u:p@db.internal:5432/edith",
        }
        values.update(overrides)
        return build_settings(**values)

    def test_valid_production_configuration_is_accepted(self) -> None:
        assert self._production().is_production is True

    def test_rejects_development_placeholder_secret(self) -> None:
        with pytest.raises(PydanticValidationError, match="development placeholder"):
            self._production(secret_key=DEVELOPMENT_SECRET_KEY)

    def test_rejects_short_secret(self) -> None:
        with pytest.raises(PydanticValidationError, match="at least 32 characters"):
            self._production(secret_key="short")

    def test_rejects_debug_mode(self) -> None:
        with pytest.raises(PydanticValidationError, match="debug must be disabled"):
            self._production(debug=True)

    def test_rejects_localhost_database(self) -> None:
        with pytest.raises(PydanticValidationError, match="localhost"):
            self._production(database_url="postgresql+asyncpg://u:p@localhost:5432/edith")

    def test_development_tolerates_every_default(self) -> None:
        """The same values must stay frictionless locally; that is the whole point."""
        settings = build_settings(app_env=AppEnv.DEVELOPMENT, debug=True)
        assert settings.secret_key == DEVELOPMENT_SECRET_KEY


class TestDerivedProperties:
    def test_docs_disabled_in_production_only(self) -> None:
        production = build_settings(
            app_env=AppEnv.PRODUCTION,
            secret_key="y" * 48,
            database_url="postgresql+asyncpg://u:p@db.internal:5432/edith",
        )
        assert production.docs_enabled is False
        assert build_settings(app_env=AppEnv.DEVELOPMENT).docs_enabled is True

    def test_auto_log_format_resolves_by_environment(self) -> None:
        development = build_settings(app_env=AppEnv.DEVELOPMENT, log_format=LogFormat.AUTO)
        staging = build_settings(app_env=AppEnv.STAGING, log_format=LogFormat.AUTO)
        assert development.resolved_log_format is LogFormat.CONSOLE
        assert staging.resolved_log_format is LogFormat.JSON

    def test_explicit_log_format_is_respected(self) -> None:
        settings = build_settings(app_env=AppEnv.DEVELOPMENT, log_format=LogFormat.JSON)
        assert settings.resolved_log_format is LogFormat.JSON

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("", []),
            ("https://a.example", ["https://a.example"]),
            (" https://a.example , https://b.example ", ["https://a.example", "https://b.example"]),
            (",,", []),
        ],
    )
    def test_cors_origins_parsing(self, raw: str, expected: list[str]) -> None:
        assert build_settings(cors_origins=raw).cors_origin_list == expected

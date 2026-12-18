"""The OpenTelemetry bootstrap.

The property under test is that telemetry never affects whether the API starts. With no
endpoint configured it does nothing; with an endpoint but no optional dependency it warns
and continues.
"""

from __future__ import annotations

import sys

import pytest
from fastapi import FastAPI

from apps.api.app.config.settings import Settings, get_settings
from apps.api.app.core.telemetry import configure_telemetry, telemetry_is_configured
from apps.api.app.main import create_app


@pytest.fixture(autouse=True)
def _clear_otel_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start from a clean slate; a developer may export OTLP variables globally."""
    for name in (
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
        "OTEL_SERVICE_NAME",
    ):
        monkeypatch.delenv(name, raising=False)


class TestDetection:
    def test_disabled_without_an_endpoint(self) -> None:
        assert telemetry_is_configured() is False

    @pytest.mark.parametrize(
        "variable",
        ["OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"],
    )
    def test_enabled_by_either_endpoint_variable(
        self, monkeypatch: pytest.MonkeyPatch, variable: str
    ) -> None:
        monkeypatch.setenv(variable, "http://collector:4317")
        assert telemetry_is_configured() is True

    def test_empty_value_counts_as_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """An empty variable is how a deployment disables export without removing it."""
        monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
        assert telemetry_is_configured() is False


class TestInstrumentation:
    def test_no_op_without_an_endpoint(self, settings: Settings) -> None:
        assert configure_telemetry(create_app(settings)) is False

    def test_missing_optional_dependency_does_not_prevent_startup(
        self, monkeypatch: pytest.MonkeyPatch, settings: Settings
    ) -> None:
        """Failing to start because a trace exporter is absent inverts the priorities."""
        monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector:4317")
        # A ``None`` entry in sys.modules makes the import raise ImportError, which is the
        # condition this exercises: endpoint configured, 'otel' extra not installed.
        monkeypatch.setitem(sys.modules, "opentelemetry.instrumentation.fastapi", None)

        app = create_app(settings)

        assert isinstance(app, FastAPI)
        assert configure_telemetry(app) is False


class TestSettingsSingleton:
    def test_get_settings_is_cached(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Every component must observe one configuration, not re-read the environment."""
        monkeypatch.setenv("EDITH_DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/edith")
        get_settings.cache_clear()
        assert get_settings() is get_settings()

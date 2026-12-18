"""HTTP surface: routing, correlation, error envelope and readiness semantics.

These run without PostgreSQL or Redis. The readiness endpoint is exercised against a
stubbed health service so the test asserts the endpoint's contract rather than the
availability of a container.
"""

from __future__ import annotations

import uuid

import httpx
import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.app.config.settings import AppEnv, Settings
from apps.api.app.core.health import CACHE_CHECK, DATABASE_CHECK, HealthCheckResult, HealthReport
from apps.api.app.dependencies.providers import get_health_service
from apps.api.app.main import create_app
from edith.core.correlation import CORRELATION_ID_HEADER
from tests.conftest import build_settings

HEALTHY_REPORT = HealthReport(
    checks=(
        HealthCheckResult(name=DATABASE_CHECK, healthy=True, latency_ms=1.2),
        HealthCheckResult(name=CACHE_CHECK, healthy=True, latency_ms=0.4),
    )
)
UNHEALTHY_REPORT = HealthReport(
    checks=(
        HealthCheckResult(name=DATABASE_CHECK, healthy=False, latency_ms=3000.0, error="timeout"),
        HealthCheckResult(name=CACHE_CHECK, healthy=True, latency_ms=0.4),
    )
)


class StubHealthService:
    def __init__(self, report: HealthReport) -> None:
        self._report = report

    async def check_all(self) -> HealthReport:
        return self._report


def override_health(app: FastAPI, report: HealthReport) -> None:
    app.dependency_overrides[get_health_service] = lambda: StubHealthService(report)


def middleware_classes(app: FastAPI) -> list[object]:
    """The middleware classes registered on ``app``, in registration order."""
    return [middleware.cls for middleware in app.user_middleware]


class TestLiveness:
    async def test_returns_alive(self, client: httpx.AsyncClient) -> None:
        response = await client.get("/health/live")
        assert response.status_code == 200
        assert response.json() == {"status": "alive"}

    async def test_touches_no_dependency(self, app: FastAPI, client: httpx.AsyncClient) -> None:
        """Liveness must not fail when a dependency is down, or a blip restarts every pod."""

        def explode() -> StubHealthService:
            raise AssertionError("liveness probed a dependency")

        app.dependency_overrides[get_health_service] = explode
        assert (await client.get("/health/live")).status_code == 200


class TestReadiness:
    async def test_ready_when_every_dependency_is_healthy(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        override_health(app, HEALTHY_REPORT)
        response = await client.get("/health/ready")
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "ready"
        assert {check["name"] for check in payload["checks"]} == {DATABASE_CHECK, CACHE_CHECK}

    async def test_unavailable_when_a_dependency_fails(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        override_health(app, UNHEALTHY_REPORT)
        response = await client.get("/health/ready")
        payload = response.json()

        assert response.status_code == 503
        assert payload["status"] == "not_ready"
        failed = next(check for check in payload["checks"] if not check["healthy"])
        assert failed["name"] == DATABASE_CHECK
        assert failed["error"] == "timeout"

    async def test_reports_per_dependency_detail(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        override_health(app, HEALTHY_REPORT)
        checks = (await client.get("/health/ready")).json()["checks"]
        assert all({"name", "healthy", "latency_ms", "error"} <= check.keys() for check in checks)


class TestMeta:
    async def test_returns_non_sensitive_metadata(
        self, client: httpx.AsyncClient, settings: Settings
    ) -> None:
        response = await client.get(f"{settings.api_v1_prefix}/meta")
        assert response.status_code == 200
        assert response.json() == {
            "name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.app_env.value,
            "api_version": "v1",
        }

    async def test_leaks_no_configuration(
        self, client: httpx.AsyncClient, settings: Settings
    ) -> None:
        """The endpoint is unauthenticated, so it must expose no infrastructure detail."""
        body = (await client.get(f"{settings.api_v1_prefix}/meta")).text
        assert "postgresql" not in body
        assert "redis" not in body
        assert settings.secret_key not in body


class TestCorrelation:
    async def test_response_always_carries_a_correlation_id(
        self, client: httpx.AsyncClient
    ) -> None:
        response = await client.get("/health/live")
        uuid.UUID(response.headers[CORRELATION_ID_HEADER])

    async def test_adopts_a_valid_inbound_identifier(self, client: httpx.AsyncClient) -> None:
        provided = str(uuid.uuid4())
        response = await client.get("/health/live", headers={CORRELATION_ID_HEADER: provided})
        assert response.headers[CORRELATION_ID_HEADER] == provided

    async def test_replaces_a_malformed_inbound_identifier(self, client: httpx.AsyncClient) -> None:
        response = await client.get(
            "/health/live", headers={CORRELATION_ID_HEADER: "'; DROP TABLE users; --"}
        )
        uuid.UUID(response.headers[CORRELATION_ID_HEADER])

    async def test_identifiers_differ_between_requests(self, client: httpx.AsyncClient) -> None:
        first = await client.get("/health/live")
        second = await client.get("/health/live")
        assert first.headers[CORRELATION_ID_HEADER] != second.headers[CORRELATION_ID_HEADER]


class TestErrorEnvelope:
    async def test_unknown_route(self, client: httpx.AsyncClient) -> None:
        response = await client.get("/does-not-exist")
        error = response.json()["error"]

        assert response.status_code == 404
        assert error["code"] == "resource_not_found"
        assert error["correlation_id"] == response.headers[CORRELATION_ID_HEADER]

    async def test_wrong_method(self, client: httpx.AsyncClient) -> None:
        response = await client.post("/health/live")
        assert response.status_code == 405
        assert response.json()["error"]["code"] == "validation_error"

    async def test_unhandled_exception_is_rendered_without_internal_detail(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        @app.get("/_test/boom")
        async def boom() -> None:
            raise RuntimeError("database password is hunter2")

        response = await client.get("/_test/boom")
        body = response.text
        error = response.json()["error"]

        assert response.status_code == 500
        assert error["code"] == "internal_error"
        assert error["message"] == "An unexpected error occurred"
        assert error["correlation_id"] == response.headers[CORRELATION_ID_HEADER]
        assert "hunter2" not in body
        assert "Traceback" not in body

    async def test_every_error_shares_one_shape(self, client: httpx.AsyncClient) -> None:
        """One envelope means a client writes one error parser."""
        for path in ("/does-not-exist", "/health/live/nested"):
            error = (await client.get(path)).json()["error"]
            assert set(error) == {"code", "message", "correlation_id", "details"}


class TestApplicationFactory:
    def test_docs_are_served_outside_production(self, settings: Settings) -> None:
        app = create_app(settings)
        assert app.docs_url == "/docs"
        assert app.openapi_url == "/openapi.json"

    def test_docs_are_disabled_in_production(self) -> None:
        production = build_settings(
            app_env=AppEnv.PRODUCTION,
            secret_key="z" * 48,
            database_url="postgresql+asyncpg://u:p@db.internal:5432/edith",
        )
        app = create_app(production)
        assert app.docs_url is None
        assert app.redoc_url is None
        assert app.openapi_url is None

    def test_each_call_builds_an_independent_application(self, settings: Settings) -> None:
        assert create_app(settings) is not create_app(settings)

    def test_cors_middleware_is_absent_without_configured_origins(self, settings: Settings) -> None:
        """An empty origin list must not install a permissive default."""
        assert CORSMiddleware not in middleware_classes(create_app(settings))

    def test_cors_middleware_is_installed_when_origins_are_configured(self) -> None:
        app = create_app(build_settings(cors_origins="https://app.example"))
        assert CORSMiddleware in middleware_classes(app)

    @pytest.mark.parametrize("route", ["/health/live", "/health/ready", "/api/v1/meta"])
    def test_phase_one_routes_appear_in_the_published_schema(
        self, settings: Settings, route: str
    ) -> None:
        """Asserted against the OpenAPI document, which is what clients actually consume."""
        assert route in create_app(settings).openapi()["paths"]

    def test_schema_declares_a_response_model_for_every_route(self, settings: Settings) -> None:
        """An undeclared response model publishes a schema that does not match reality."""
        paths = create_app(settings).openapi()["paths"]
        for path, operations in paths.items():
            for method, operation in operations.items():
                success = operation["responses"].get("200")
                assert success is not None, f"{method.upper()} {path} declares no 200 response"
                assert "content" in success, f"{method.upper()} {path} declares no response body"

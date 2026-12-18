"""Readiness against real PostgreSQL and Redis.

The unit suite proves the endpoint's contract with a stubbed health service. This proves
the other half: that the engine, the Redis client and the probes are wired to services
that actually exist.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI

from apps.api.app.config.settings import Settings
from apps.api.app.core.health import CACHE_CHECK, DATABASE_CHECK
from apps.api.app.dependencies.container import ApplicationResources
from apps.api.app.dependencies.providers import RESOURCES_STATE_KEY

pytestmark = pytest.mark.integration


class TestReadinessAgainstLiveServices:
    async def test_reports_ready(self, live_client: httpx.AsyncClient) -> None:
        response = await live_client.get("/health/ready")
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "ready"
        assert all(check["healthy"] for check in payload["checks"])

    async def test_probes_both_dependencies(self, live_client: httpx.AsyncClient) -> None:
        checks = (await live_client.get("/health/ready")).json()["checks"]
        assert {check["name"] for check in checks} == {DATABASE_CHECK, CACHE_CHECK}

    async def test_latency_is_measured(self, live_client: httpx.AsyncClient) -> None:
        checks = (await live_client.get("/health/ready")).json()["checks"]
        assert all(check["latency_ms"] > 0 for check in checks)


class TestReadinessWhenDependenciesAreDown:
    async def test_unreachable_database_yields_503(self, live_services: Settings) -> None:
        """Pointed at a closed port, readiness must report 503 rather than 200 or hang."""
        broken = live_services.model_copy(
            update={
                "database_url": "postgresql+asyncpg://edith:edith@127.0.0.1:1/edith",
                "health_check_timeout_seconds": 2.0,
            }
        )
        from apps.api.app.main import create_app

        app = create_app(broken)
        resources = ApplicationResources.create(broken)
        setattr(app.state, RESOURCES_STATE_KEY, resources)
        try:
            transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
                response = await client.get("/health/ready")
        finally:
            await resources.aclose()

        payload = response.json()
        database = next(c for c in payload["checks"] if c["name"] == DATABASE_CHECK)

        assert response.status_code == 503
        assert payload["status"] == "not_ready"
        assert database["healthy"] is False
        assert database["error"]
        assert "edith:edith" not in response.text


class TestLifespan:
    async def test_resources_are_attached_on_startup(self, live_app: FastAPI) -> None:
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        assert isinstance(resources, ApplicationResources)

    async def test_liveness_works_through_the_real_lifespan(
        self, live_client: httpx.AsyncClient
    ) -> None:
        assert (await live_client.get("/health/live")).status_code == 200

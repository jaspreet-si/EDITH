"""Shared test fixtures.

Unit tests build an application whose process-scoped resources are constructed but never
connected. Both the SQLAlchemy pool and the Redis pool connect lazily, so this is enough
to exercise routing, middleware, dependency wiring and error handling without a single
container running.

Tests that genuinely need PostgreSQL and Redis live in ``tests/integration`` and are
marked ``integration``.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator

import httpx
import pytest
from fastapi import FastAPI

from apps.api.app.config.settings import AppEnv, Settings
from apps.api.app.dependencies.container import ApplicationResources
from apps.api.app.main import create_app

TEST_DATABASE_URL = "postgresql+asyncpg://edith:edith@localhost:5432/edith"
TEST_REDIS_URL = "redis://localhost:6379/0"


def build_settings(**overrides: object) -> Settings:
    """Build settings for a test, ignoring any ``.env`` present on the machine.

    ``_env_file=None`` matters: without it a developer's local ``.env`` would silently
    change what the tests assert, which is the kind of failure that only reproduces on one
    person's laptop.
    """
    values: dict[str, object] = {
        "app_env": AppEnv.DEVELOPMENT,
        "database_url": TEST_DATABASE_URL,
        "redis_url": TEST_REDIS_URL,
        "log_level": "WARNING",
        "health_check_timeout_seconds": 2.0,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.fixture
def settings() -> Settings:
    return build_settings()


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    """An application with resources attached but no lifespan and no connections."""
    application = create_app(settings)
    resources = ApplicationResources.create(settings)
    application.state.resources = resources
    try:
        yield application
    finally:
        await resources.aclose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """An HTTP client bound to the application.

    ``raise_app_exceptions=False`` lets a test assert the 500 envelope that an unhandled
    exception produces, instead of having the exception re-raised into the test itself.
    """
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client


@pytest.fixture
def integration_settings() -> Settings:
    """Settings for tests that talk to real services.

    Reads the same variables the application does, so a developer and CI point the suite
    at their services the same way they point the app at them.
    """
    return build_settings(
        database_url=os.environ.get("EDITH_DATABASE_URL", TEST_DATABASE_URL),
        redis_url=os.environ.get("EDITH_REDIS_URL", TEST_REDIS_URL),
    )


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> Iterator[None]:
    """Clear the cached settings singleton around every test.

    ``get_settings`` is ``lru_cache``d for the process. A test that calls it would
    otherwise pin one configuration for the rest of the session.
    """
    from apps.api.app.config.settings import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

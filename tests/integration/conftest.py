"""Fixtures for tests that require live PostgreSQL and Redis.

Every test in this package is marked ``integration``. Each one first verifies that the
services are reachable and skips otherwise, so ``pytest`` on a machine with no containers
reports skips rather than a wall of connection errors that look like real failures.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from apps.api.app.config.settings import Settings
from apps.api.app.main import create_app

pytestmark = pytest.mark.integration

SKIP_REASON = "PostgreSQL and Redis are required; start them with 'docker compose up -d'"


async def _postgres_is_reachable(settings: Settings) -> bool:
    engine = create_async_engine(settings.database_url, connect_args={"statement_cache_size": 0})
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        return False
    else:
        return True
    finally:
        await engine.dispose()


async def _redis_is_reachable(settings: Settings) -> bool:
    client = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
    try:
        await client.ping()
    except Exception:
        return False
    else:
        return True
    finally:
        await client.aclose()


@pytest.fixture
async def live_services(integration_settings: Settings) -> Settings:
    """Skip the test unless both services answer."""
    if not await _postgres_is_reachable(integration_settings):
        pytest.skip(SKIP_REASON)
    if not await _redis_is_reachable(integration_settings):
        pytest.skip(SKIP_REASON)
    return integration_settings


@pytest.fixture
async def live_app(live_services: Settings) -> AsyncIterator[FastAPI]:
    """An application started through its real lifespan.

    This is the only place the lifespan runs, which makes it the only place that proves
    resources are actually created on startup and released on shutdown.
    """
    application = create_app(live_services)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def live_client(live_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=live_app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

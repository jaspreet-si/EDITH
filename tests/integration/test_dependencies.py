"""Request-scoped dependencies against real services.

The behaviour worth proving here is transactional: a session handed to a handler must roll
back when the handler fails, so a half-finished unit of work is never left visible to the
next request that borrows that pooled connection.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from sqlalchemy import text

from apps.api.app.dependencies.container import ApplicationResources
from apps.api.app.dependencies.providers import (
    RESOURCES_STATE_KEY,
    get_cache,
    get_db_session,
    get_request_settings,
    get_resources,
)
from edith.core.cache import CachePort

pytestmark = pytest.mark.integration


class TestResourceLookup:
    def test_resources_are_read_from_application_state(self, live_app: FastAPI) -> None:
        class StubRequest:
            app = live_app

        resources = get_resources(StubRequest())  # type: ignore[arg-type]
        assert isinstance(resources, ApplicationResources)

    def test_settings_come_from_the_same_resources(self, live_app: FastAPI) -> None:
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        assert get_request_settings(resources) is resources.settings

    def test_cache_is_exposed_through_the_port(self, live_app: FastAPI) -> None:
        """Typed as the port so handlers cannot reach for Redis-specific behaviour."""
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        assert isinstance(get_cache(resources), CachePort)


class TestDatabaseSession:
    async def test_yields_a_usable_session(self, live_app: FastAPI) -> None:
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        generator = get_db_session(resources)
        session = await anext(generator)
        try:
            result = await session.execute(text("SELECT 1"))
            assert result.scalar_one() == 1
        finally:
            await generator.aclose()

    async def test_failure_rolls_the_transaction_back(self, live_app: FastAPI) -> None:
        """A handler that raises must leave nothing behind for the next borrower."""
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        table = f"rollback_probe_{uuid.uuid4().hex[:8]}"

        generator = get_db_session(resources)
        session = await anext(generator)
        await session.execute(text(f"CREATE TABLE {table} (id int)"))
        with pytest.raises(RuntimeError):
            await generator.athrow(RuntimeError("handler failed"))

        async with resources.session_factory() as verification:
            exists = await verification.execute(
                text("SELECT to_regclass(:name) IS NOT NULL"), {"name": table}
            )
            assert exists.scalar_one() is False

    async def test_each_call_yields_a_distinct_session(self, live_app: FastAPI) -> None:
        """Sharing one session across requests would leak one caller's pending work."""
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        first = get_db_session(resources)
        second = get_db_session(resources)
        try:
            assert await anext(first) is not await anext(second)
        finally:
            await first.aclose()
            await second.aclose()


class TestCacheAgainstRedis:
    async def test_round_trip(self, live_app: FastAPI) -> None:
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        cache = resources.cache
        key = f"edith:test:{uuid.uuid4()}"

        await cache.set(key, "value", ttl_seconds=30)
        try:
            assert await cache.get(key) == "value"
        finally:
            await cache.delete(key)

        assert await cache.get(key) is None

    async def test_ping(self, live_app: FastAPI) -> None:
        resources = getattr(live_app.state, RESOURCES_STATE_KEY)
        assert await resources.cache.ping() is True

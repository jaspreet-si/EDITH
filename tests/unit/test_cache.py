"""The cache port contract, exercised through the in-memory adapter."""

from __future__ import annotations

import pytest

from edith.core.cache import CachePort, InMemoryCache


@pytest.fixture
def cache() -> InMemoryCache:
    return InMemoryCache()


class TestContract:
    def test_in_memory_cache_satisfies_the_port(self, cache: InMemoryCache) -> None:
        assert isinstance(cache, CachePort)

    def test_redis_adapter_satisfies_the_port(self) -> None:
        """Structural check only; no connection is opened."""
        from unittest.mock import MagicMock

        from edith.core.redis_cache import RedisCache

        assert isinstance(RedisCache(MagicMock()), CachePort)


class TestBehaviour:
    async def test_round_trip(self, cache: InMemoryCache) -> None:
        await cache.set("key", "value")
        assert await cache.get("key") == "value"

    async def test_missing_key_returns_none(self, cache: InMemoryCache) -> None:
        assert await cache.get("absent") is None

    async def test_overwrite(self, cache: InMemoryCache) -> None:
        await cache.set("key", "first")
        await cache.set("key", "second")
        assert await cache.get("key") == "second"

    async def test_delete(self, cache: InMemoryCache) -> None:
        await cache.set("key", "value")
        await cache.delete("key")
        assert await cache.get("key") is None

    async def test_deleting_a_missing_key_is_not_an_error(self, cache: InMemoryCache) -> None:
        await cache.delete("absent")

    async def test_ping(self, cache: InMemoryCache) -> None:
        assert await cache.ping() is True


class TestExpiry:
    async def test_value_survives_until_the_ttl_elapses(
        self,
        cache: InMemoryCache,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        clock = 1000.0
        monkeypatch.setattr("edith.core.cache.time.monotonic", lambda: clock)
        await cache.set("key", "value", ttl_seconds=60)
        assert await cache.get("key") == "value"

    async def test_value_disappears_after_the_ttl(
        self,
        cache: InMemoryCache,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        clock = 1000.0
        monkeypatch.setattr("edith.core.cache.time.monotonic", lambda: clock)
        await cache.set("key", "value", ttl_seconds=60)

        clock = 1061.0
        assert await cache.get("key") is None

    async def test_no_ttl_means_no_expiry(
        self,
        cache: InMemoryCache,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        clock = 1000.0
        monkeypatch.setattr("edith.core.cache.time.monotonic", lambda: clock)
        await cache.set("key", "value")

        clock = 1_000_000.0
        assert await cache.get("key") == "value"

    async def test_clear_drops_everything(self, cache: InMemoryCache) -> None:
        await cache.set("a", "1")
        await cache.set("b", "2")
        cache.clear()
        assert await cache.get("a") is None
        assert await cache.get("b") is None

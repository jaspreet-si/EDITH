"""The Redis cache adapter, exercised against a fake client.

No server is involved. What is being checked is the adapter's translation layer: that it
forwards the right arguments, and that it returns text regardless of whether the client
was configured to decode responses.
"""

from __future__ import annotations

from typing import Any

import pytest

from edith.core.redis_cache import RedisCache


class FakeRedisClient:
    """Records calls and returns scripted values."""

    def __init__(self, *, value: Any = None, ping_result: bool = True) -> None:
        self.value = value
        self.ping_result = ping_result
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    async def get(self, key: str) -> Any:
        self.calls.append(("get", (key,), {}))
        return self.value

    async def set(self, key: str, value: str, *, ex: int | None = None) -> None:
        self.calls.append(("set", (key, value), {"ex": ex}))

    async def delete(self, key: str) -> None:
        self.calls.append(("delete", (key,), {}))

    async def ping(self) -> bool:
        self.calls.append(("ping", (), {}))
        return self.ping_result


def build(**kwargs: Any) -> tuple[RedisCache, FakeRedisClient]:
    client = FakeRedisClient(**kwargs)
    return RedisCache(client), client  # type: ignore[arg-type]


class TestGet:
    async def test_returns_decoded_text(self) -> None:
        cache, _ = build(value="value")
        assert await cache.get("key") == "value"

    async def test_decodes_bytes_from_a_client_without_response_decoding(self) -> None:
        cache, _ = build(value=b"value")
        assert await cache.get("key") == "value"

    async def test_missing_key_returns_none(self) -> None:
        cache, _ = build(value=None)
        assert await cache.get("key") is None


class TestSet:
    async def test_forwards_the_ttl_as_an_expiry(self) -> None:
        cache, client = build()
        await cache.set("key", "value", ttl_seconds=30)
        assert client.calls == [("set", ("key", "value"), {"ex": 30})]

    async def test_omitted_ttl_means_no_expiry(self) -> None:
        cache, client = build()
        await cache.set("key", "value")
        assert client.calls == [("set", ("key", "value"), {"ex": None})]


class TestDeleteAndPing:
    async def test_delete_forwards_the_key(self) -> None:
        cache, client = build()
        await cache.delete("key")
        assert client.calls == [("delete", ("key",), {})]

    @pytest.mark.parametrize("result", [True, False])
    async def test_ping_reports_the_client_result(self, result: bool) -> None:
        cache, _ = build(ping_result=result)
        assert await cache.ping() is result

"""Redis adapter for :class:`~edith.core.cache.CachePort`.

Kept in its own module so that importing the port does not pull in ``redis``. Domain code
imports :class:`~edith.core.cache.CachePort`; only composition roots construct this class.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from redis.asyncio import Redis


class RedisCache:
    """:class:`~edith.core.cache.CachePort` backed by Redis.

    The client is injected rather than constructed here: its connection pool is a
    process-scoped resource owned by the application lifespan, and a cache adapter has no
    business deciding when that pool opens or closes.
    """

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def get(self, key: str) -> str | None:
        value = await self._client.get(key)
        if value is None:
            return None
        # The client is created with decode_responses=True, so this is already text. The
        # bytes branch keeps the adapter honest for a client configured without it.
        return value if isinstance(value, str) else bytes(value).decode()

    async def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None:
        await self._client.set(key, value, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def ping(self) -> bool:
        result: bool = await self._client.ping()
        return result

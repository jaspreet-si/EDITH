"""The cache port and its adapters.

Domain code depends on :class:`CachePort`, never on ``redis``. That keeps the Redis client
out of the domain layer and lets tests run against :class:`InMemoryCache` without a server.

A cache is never the only copy of anything that matters. Every value stored through this
port must be reconstructible from PostgreSQL or object storage.
"""

from __future__ import annotations

import time
from typing import Protocol, runtime_checkable


@runtime_checkable
class CachePort(Protocol):
    """Minimal key/value cache contract.

    Deliberately small. A richer interface (sets, counters, locks) will be added when a
    concrete feature needs it, rather than speculatively.
    """

    async def get(self, key: str) -> str | None:
        """Return the value for ``key``, or ``None`` if absent or expired."""
        ...

    async def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None:
        """Store ``value`` under ``key``, optionally expiring after ``ttl_seconds``."""
        ...

    async def delete(self, key: str) -> None:
        """Remove ``key``. Missing keys are not an error."""
        ...

    async def ping(self) -> bool:
        """Return ``True`` when the backing store is reachable."""
        ...


class InMemoryCache:
    """Process-local :class:`CachePort` implementation for tests and local tooling.

    Not suitable for production: it is per-process, so nothing is shared across the API and
    its workers, and it holds no memory bound. Expiry is evaluated lazily on read, which is
    sufficient for the short-lived processes that use it.
    """

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    async def get(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and expires_at <= time.monotonic():
            self._store.pop(key, None)
            return None
        return value

    async def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None:
        expires_at = time.monotonic() + ttl_seconds if ttl_seconds is not None else None
        self._store[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def ping(self) -> bool:
        return True

    def clear(self) -> None:
        """Drop every entry. Test helper; not part of :class:`CachePort`."""
        self._store.clear()

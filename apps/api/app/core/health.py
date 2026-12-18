"""Dependency health probing.

Liveness and readiness answer different questions and are kept apart deliberately.
Liveness asks "is this process wedged"; readiness asks "can this process serve traffic".
Wiring a liveness probe to a shared dependency means that when the database blips, every
replica is killed at once — turning a brief dependency outage into a full restart storm.

Probes run concurrently and under an explicit timeout, so a hung dependency delays
readiness by the timeout rather than by however long the socket takes to give up.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.api.app.core.logging import get_logger
from edith.core.cache import CachePort

logger = get_logger(__name__)

DATABASE_CHECK = "postgresql"
CACHE_CHECK = "redis"

type Probe = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class HealthCheckResult:
    """The outcome of probing a single dependency."""

    name: str
    healthy: bool
    latency_ms: float
    error: str | None = None


@dataclass(frozen=True, slots=True)
class HealthReport:
    """The aggregate readiness verdict."""

    checks: tuple[HealthCheckResult, ...]

    @property
    def healthy(self) -> bool:
        return all(check.healthy for check in self.checks)


def _safe_reason(exc: BaseException) -> str:
    """Describe a failure without leaking topology.

    Driver exception messages routinely embed hostnames, ports, usernames and occasionally
    the password from the connection URL. The exception class name says enough to
    distinguish a timeout from a refused connection from an auth failure, and says nothing
    an attacker can use.
    """
    if isinstance(exc, TimeoutError):
        return "timeout"
    return type(exc).__name__


class HealthService:
    """Probes the dependencies the API needs in order to serve requests."""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        cache: CachePort,
        timeout_seconds: float,
    ) -> None:
        self._session_factory = session_factory
        self._cache = cache
        self._timeout_seconds = timeout_seconds

    async def check_all(self) -> HealthReport:
        """Probe every dependency concurrently and return the aggregate verdict."""
        database, cache = await asyncio.gather(
            self._run_check(DATABASE_CHECK, self._probe_database),
            self._run_check(CACHE_CHECK, self._probe_cache),
        )
        return HealthReport(checks=(database, cache))

    async def _run_check(self, name: str, probe: Probe) -> HealthCheckResult:
        started = time.perf_counter()
        try:
            await asyncio.wait_for(probe(), timeout=self._timeout_seconds)
        except Exception as exc:
            reason = _safe_reason(exc)
            logger.warning("health.check_failed", check=name, reason=reason)
            return HealthCheckResult(
                name=name,
                healthy=False,
                latency_ms=self._elapsed_ms(started),
                error=reason,
            )
        return HealthCheckResult(name=name, healthy=True, latency_ms=self._elapsed_ms(started))

    async def _probe_database(self) -> None:
        async with self._session_factory() as session:
            await session.execute(text("SELECT 1"))

    async def _probe_cache(self) -> None:
        if not await self._cache.ping():
            raise RuntimeError("Cache ping returned a falsy response")

    @staticmethod
    def _elapsed_ms(started: float) -> float:
        return round((time.perf_counter() - started) * 1000, 2)

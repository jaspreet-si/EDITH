"""Dependency health probing.

The behaviour that matters here is not "does SELECT 1 work" but what happens when it does
not: the probe must time out rather than hang, must report a reason that leaks nothing,
and must not let one slow dependency serialize behind another.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Self

import pytest

from apps.api.app.core.health import CACHE_CHECK, DATABASE_CHECK, HealthService
from edith.core.cache import CachePort

CONNECTION_URL_WITH_SECRET = "postgresql+asyncpg://edith:sup3rs3cret@db.internal:5432/edith"


class FakeSession:
    """Stands in for an ``AsyncSession``."""

    def __init__(self, *, error: Exception | None = None, delay: float = 0.0) -> None:
        self._error = error
        self._delay = delay

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_exc_info: object) -> bool:
        return False

    async def execute(self, _statement: Any) -> None:
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._error is not None:
            raise self._error


class FakeCache(CachePort):
    """Stands in for the Redis-backed cache."""

    def __init__(
        self,
        *,
        result: bool = True,
        error: Exception | None = None,
        delay: float = 0.0,
    ) -> None:
        self._result = result
        self._error = error
        self._delay = delay

    async def get(self, key: str) -> str | None:
        raise NotImplementedError

    async def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None:
        raise NotImplementedError

    async def delete(self, key: str) -> None:
        raise NotImplementedError

    async def ping(self) -> bool:
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._error is not None:
            raise self._error
        return self._result


def build_service(
    *,
    session: FakeSession | None = None,
    cache: CachePort | None = None,
    timeout_seconds: float = 1.0,
) -> HealthService:
    resolved_session = session or FakeSession()
    return HealthService(
        session_factory=lambda: resolved_session,  # type: ignore[arg-type]
        cache=cache or FakeCache(),
        timeout_seconds=timeout_seconds,
    )


class TestHealthyPath:
    async def test_reports_every_dependency(self) -> None:
        report = await build_service().check_all()
        assert report.healthy is True
        assert {check.name for check in report.checks} == {DATABASE_CHECK, CACHE_CHECK}

    async def test_records_latency(self) -> None:
        report = await build_service().check_all()
        assert all(check.latency_ms >= 0 for check in report.checks)

    async def test_healthy_checks_carry_no_error(self) -> None:
        report = await build_service().check_all()
        assert all(check.error is None for check in report.checks)


class TestFailurePaths:
    async def test_database_failure_marks_the_report_unhealthy(self) -> None:
        service = build_service(session=FakeSession(error=ConnectionRefusedError("refused")))
        report = await service.check_all()

        database = next(c for c in report.checks if c.name == DATABASE_CHECK)
        cache = next(c for c in report.checks if c.name == CACHE_CHECK)

        assert report.healthy is False
        assert database.healthy is False
        assert database.error == "ConnectionRefusedError"
        assert cache.healthy is True

    async def test_cache_failure_marks_the_report_unhealthy(self) -> None:
        service = build_service(cache=FakeCache(error=OSError("no route")))
        report = await service.check_all()

        assert report.healthy is False
        assert next(c for c in report.checks if c.name == CACHE_CHECK).error == "OSError"

    async def test_falsy_ping_is_a_failure(self) -> None:
        """A ping that returns without raising but reports nothing is not success."""
        service = build_service(cache=FakeCache(result=False))
        report = await service.check_all()
        assert report.healthy is False

    async def test_slow_dependency_times_out(self) -> None:
        service = build_service(session=FakeSession(delay=5.0), timeout_seconds=0.05)
        started = time.perf_counter()
        report = await service.check_all()
        elapsed = time.perf_counter() - started

        database = next(c for c in report.checks if c.name == DATABASE_CHECK)
        assert database.healthy is False
        assert database.error == "timeout"
        assert elapsed < 1.0, "probe waited on the dependency instead of its own deadline"


class TestFailureReasonSafety:
    async def test_reason_omits_credentials_and_hosts(self) -> None:
        """Driver errors embed the DSN. Only the exception class name is reported."""
        service = build_service(
            session=FakeSession(error=ConnectionError(CONNECTION_URL_WITH_SECRET))
        )
        report = await service.check_all()
        database = next(c for c in report.checks if c.name == DATABASE_CHECK)

        assert database.error == "ConnectionError"
        assert "sup3rs3cret" not in str(report)
        assert "db.internal" not in str(report)


class TestConcurrency:
    async def test_probes_run_in_parallel(self) -> None:
        """Serialized probes would make readiness as slow as the sum of its timeouts."""
        delay = 0.2
        service = build_service(
            session=FakeSession(delay=delay),
            cache=FakeCache(delay=delay),
            timeout_seconds=2.0,
        )

        started = time.perf_counter()
        report = await service.check_all()
        elapsed = time.perf_counter() - started

        assert report.healthy is True
        assert elapsed == pytest.approx(delay, abs=0.15)

"""The composition root.

:class:`ApplicationResources` owns the handful of genuinely process-scoped objects: the
SQLAlchemy engine, the session factory, and the Redis client. These are connection pools
and stateless clients, which is the only category of thing that may be a process-wide
singleton here.

Tenant-, user-, session- and agent-scoped state is never stored on this object. It is
created per request or per unit of work, so that a value belonging to one tenant can never
be observed by another.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from apps.api.app.config.settings import Settings
from apps.api.app.database.engine import create_database_engine, create_session_factory
from edith.core.cache import CachePort
from edith.core.redis_cache import RedisCache


def create_redis_client(settings: Settings) -> Redis:
    """Build the Redis client and its connection pool.

    Both the connect and the operation timeout are set. A client that blocks indefinitely
    on an unreachable Redis turns a cache outage into an API outage, which is precisely
    the failure mode the cache was supposed to prevent.
    """
    return Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_timeout=settings.redis_timeout_seconds,
        socket_connect_timeout=settings.redis_timeout_seconds,
        max_connections=settings.redis_max_connections,
        health_check_interval=30,
    )


@dataclass(slots=True)
class ApplicationResources:
    """Process-scoped resources owned by the application lifespan."""

    settings: Settings
    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]
    redis: Redis
    cache: CachePort

    @classmethod
    def create(cls, settings: Settings) -> Self:
        """Construct every resource.

        Construction opens no connections: both the SQLAlchemy pool and the Redis pool
        connect lazily. That is intentional, so the API can start and report itself
        un-ready through ``/health/ready`` rather than crash-looping while a dependency
        is still coming up.
        """
        engine = create_database_engine(settings)
        redis = create_redis_client(settings)
        return cls(
            settings=settings,
            engine=engine,
            session_factory=create_session_factory(engine),
            redis=redis,
            cache=RedisCache(redis),
        )

    async def aclose(self) -> None:
        """Release every resource.

        Both pools are closed even if the first close fails, so a misbehaving Redis cannot
        leak database connections on shutdown.
        """
        try:
            await self.redis.aclose()
        finally:
            await self.engine.dispose()

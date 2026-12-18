"""Async engine and session factory construction.

The engine owns a connection pool and is process-scoped: it is created once by the
application lifespan and disposed on shutdown. Sessions are request-scoped and are created
per unit of work.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from apps.api.app.config.settings import Settings


def create_database_engine(settings: Settings) -> AsyncEngine:
    """Build the async engine from validated settings."""
    return create_async_engine(
        settings.database_url,
        echo=settings.database_echo,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        # Recycle before typical proxy and load-balancer idle timeouts, so the pool hands
        # out a connection the server has already closed as rarely as possible.
        pool_recycle=1800,
        # Verify a pooled connection before use. Costs one cheap round trip and removes the
        # class of failures where the first query after an idle period dies.
        pool_pre_ping=True,
        connect_args={
            "command_timeout": settings.database_command_timeout_seconds,
            # Statement caching interacts badly with connection poolers in transaction
            # mode, which is how this will be deployed on AWS.
            "statement_cache_size": 0,
        },
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build the session factory bound to ``engine``.

    ``expire_on_commit`` is disabled so that attributes remain readable after a commit;
    with it enabled, every post-commit attribute access triggers a lazy refresh, which
    raises under async SQLAlchemy.
    """
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

"""FastAPI dependency providers.

Request-scoped objects are built here from the process-scoped
:class:`~apps.api.app.dependencies.container.ApplicationResources` that the lifespan
placed on ``app.state``. Reaching through ``request.app.state`` rather than a module-level
global is what lets a test build an application with different settings in the same
process.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.app.config.settings import Settings
from apps.api.app.core.health import HealthService
from apps.api.app.dependencies.container import ApplicationResources
from edith.core.cache import CachePort

RESOURCES_STATE_KEY = "resources"


def get_resources(request: Request) -> ApplicationResources:
    """Return the process-scoped resources for this application."""
    resources = getattr(request.app.state, RESOURCES_STATE_KEY, None)
    if resources is None:  # pragma: no cover - only reachable if the lifespan was skipped
        raise RuntimeError(
            "Application resources are unavailable. The application lifespan did not run."
        )
    assert isinstance(resources, ApplicationResources)
    return resources


def get_request_settings(
    resources: Annotated[ApplicationResources, Depends(get_resources)],
) -> Settings:
    """Return the settings this application was built with."""
    return resources.settings


async def get_db_session(
    resources: Annotated[ApplicationResources, Depends(get_resources)],
) -> AsyncGenerator[AsyncSession]:
    """Yield a request-scoped database session.

    The session is not committed here. A handler owns its unit of work and commits
    explicitly, because only the handler knows which writes belong in one transaction.
    An exception rolls the transaction back before the session is returned to the pool.
    """
    async with resources.session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


def get_cache(
    resources: Annotated[ApplicationResources, Depends(get_resources)],
) -> CachePort:
    """Return the cache port.

    Typed as :class:`~edith.core.cache.CachePort` rather than the Redis adapter so that
    handlers cannot reach for Redis-specific behaviour.
    """
    return resources.cache


def get_health_service(
    resources: Annotated[ApplicationResources, Depends(get_resources)],
) -> HealthService:
    """Return a health service bound to this application's dependencies."""
    return HealthService(
        session_factory=resources.session_factory,
        cache=resources.cache,
        timeout_seconds=resources.settings.health_check_timeout_seconds,
    )

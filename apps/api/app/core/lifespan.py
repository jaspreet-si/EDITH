"""Application lifespan.

Owns the process-scoped resources: they are created when the application starts and
released when it stops. Nothing is constructed at import time, so importing the module
never opens a socket and tests can build an application with their own settings.

Database migrations are deliberately *not* run here. Running them on startup makes a
rolling deployment race itself, with several replicas attempting the same migration
concurrently. Migrations are a separate, deliberate step.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from apps.api.app.config.settings import Settings
from apps.api.app.core.logging import get_logger
from apps.api.app.dependencies.container import ApplicationResources
from apps.api.app.dependencies.providers import RESOURCES_STATE_KEY

logger = get_logger(__name__)


def build_lifespan(settings: Settings) -> object:
    """Return a lifespan context manager bound to ``settings``."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        resources = ApplicationResources.create(settings)
        setattr(app.state, RESOURCES_STATE_KEY, resources)
        logger.info(
            "application.startup",
            app_name=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env.value,
        )
        try:
            yield
        finally:
            await resources.aclose()
            logger.info("application.shutdown")

    return lifespan

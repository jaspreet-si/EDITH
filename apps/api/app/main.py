"""FastAPI application factory.

``create_app`` is a factory, and there is deliberately no module-level ``app``. Building
an application at import time opens a connection pool as a side effect of an import and
makes it impossible for a test to supply different settings in the same process.

Uvicorn is pointed at the factory instead::

    uvicorn apps.api.app.main:create_app --factory
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.app.api.health import router as health_router
from apps.api.app.api.v1.router import v1_router
from apps.api.app.config.settings import Settings, get_settings
from apps.api.app.core.exception_handlers import register_exception_handlers
from apps.api.app.core.lifespan import build_lifespan
from apps.api.app.core.logging import configure_logging, get_logger
from apps.api.app.core.telemetry import configure_telemetry
from apps.api.app.middleware.access_log import AccessLogMiddleware
from apps.api.app.middleware.correlation import CorrelationIdMiddleware

logger = get_logger(__name__)

APP_DESCRIPTION = """
E.D.I.T.H. — an autonomous, voice-enabled personal computer control platform.

This deployment exposes the Phase 1 core backend foundation: health probes and service
metadata. Authentication, devices, tasks, agents and knowledge retrieval arrive in later
phases; see `docs/lld/implementation-roadmap.md`.
""".strip()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the EDITH API application."""
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        description=APP_DESCRIPTION,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=build_lifespan(settings),  # type: ignore[arg-type]
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    app.state.settings = settings

    _register_middleware(app, settings)
    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(v1_router, prefix=settings.api_v1_prefix)

    configure_telemetry(app)
    return app


def _register_middleware(app: FastAPI, settings: Settings) -> None:
    """Install the middleware stack.

    Starlette applies middleware in reverse registration order, so the last one added is
    the outermost. Correlation is registered last and therefore runs first: every other
    layer, including access logging and error rendering, needs the correlation ID to
    already be bound.
    """
    origins = settings.cors_origin_list
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(CorrelationIdMiddleware)

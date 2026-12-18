"""Optional OpenTelemetry bootstrap.

Export is configured exclusively through the standard ``OTEL_*`` environment variables, so
there is no EDITH-specific telemetry configuration to learn. With no
``OTEL_EXPORTER_OTLP_ENDPOINT`` set, this is a no-op and the SDK is never imported, which
keeps local development and CI free of a collector dependency.

Phase 1 ships instrumentation only. Metrics, dashboards and the Langfuse and Sentry
integrations arrive in Phase 10. See
``docs/adr/0003-correlation-and-observability-bootstrap.md``.
"""

from __future__ import annotations

import os

from fastapi import FastAPI

from apps.api.app.core.logging import get_logger

logger = get_logger(__name__)

OTLP_ENDPOINT_VARIABLES = (
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
)


def telemetry_is_configured() -> bool:
    """Return ``True`` when an OTLP endpoint is configured."""
    return any(os.environ.get(name) for name in OTLP_ENDPOINT_VARIABLES)


def configure_telemetry(app: FastAPI) -> bool:
    """Instrument ``app`` when telemetry is configured.

    Returns whether instrumentation was installed. A missing optional dependency is
    reported and ignored rather than raised: telemetry is observability, and failing to
    start the API because a trace exporter is absent inverts that priority.
    """
    if not telemetry_is_configured():
        return False

    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    except ImportError:
        logger.warning(
            "telemetry.unavailable",
            reason="OTLP endpoint configured but the 'otel' extra is not installed",
        )
        return False

    FastAPIInstrumentor.instrument_app(app)
    logger.info("telemetry.enabled", service_name=os.environ.get("OTEL_SERVICE_NAME"))
    return True

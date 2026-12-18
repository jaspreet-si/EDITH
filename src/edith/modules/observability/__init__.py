"""Observability: shared tracing and metrics helpers.

**Phase 1** (bootstrap), expanded in **Phase 10**.

Owns: helpers that every runtime uses to emit consistent telemetry.

Phase 1 deliberately ships correlation IDs and structured logging only — see
``docs/adr/0003-correlation-and-observability-bootstrap.md``. OpenTelemetry export is
configured exclusively through standard ``OTEL_*`` environment variables and is a no-op
when no endpoint is set, so local development and CI need no collector.

Boundary: telemetry never carries secrets, access tokens, request bodies or document
contents.
"""

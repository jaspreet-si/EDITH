# ADR 0003 — Correlation IDs and a minimal observability bootstrap

- **Status:** Accepted
- **Date:** 2026-12-18
- **Phase:** 1

## Context

A single EDITH instruction fans out across an API request, an agent run, several queue
messages, one or more desktop executions, and a stream of result events. When something
goes wrong — a command fails, a model loops, a device drops — the operator's first question
is always "show me everything that happened for this request". Without a shared identifier
threaded through every hop, answering that means correlating timestamps by hand.

The full observability stack the project calls for (OpenTelemetry, Prometheus, Grafana,
Langfuse, Sentry) is Phase 10 work. But the *identifier* has to exist from the first line
of code: retrofitting correlation into a system that already has five hops is far more
expensive than starting with it.

## Decision

**Ship correlation now, defer dashboards.**

1. **Correlation ID at the edge.** Middleware adopts an inbound `X-Correlation-ID` or
   generates a UUID4, stores it in a `contextvar`, and echoes it on the response.
2. **Structured logging from day one.** `structlog` emits JSON in non-development
   environments and human-readable output in development. Every log line carries the
   correlation ID automatically through a contextvar processor, with no call-site effort.
3. **The correlation ID is part of the public error contract.** Every error response
   includes it, so a user-reported failure is directly searchable in logs.
4. **Propagation points are defined now**, even where unimplemented: queue event envelopes
   carry `correlation_id` and `causation_id`; device protocol frames carry `correlation_id`;
   model spans carry it as an attribute.
5. **OpenTelemetry is opt-in and no-op by default.** Export is configured exclusively
   through standard `OTEL_*` environment variables. With no endpoint set, no exporter is
   installed and there is no overhead. This keeps CI fast and local development free of
   collector dependencies.
6. **No secrets or payloads in logs.** Request bodies, headers other than the correlation
   ID, document contents and tokens are never logged.

## Consequences

**Positive**

- Debugging a multi-hop failure is a single log query from the first week.
- Adding real tracing later is configuration, not instrumentation: spans already have a
  correlating attribute and the context is already propagated.
- Structured logs are machine-queryable without a parsing layer.

**Negative**

- JSON logs are less pleasant to read raw. Mitigated by console rendering in development.
- Contextvar propagation requires care across manually spawned tasks: anything created with
  `asyncio.create_task` must copy context or rebind explicitly. Documented for contributors.

## Alternatives considered

**Full OTEL plus Prometheus and Grafana in Phase 1.** Rejected as premature: it adds
containers and CI weight before there is anything meaningful to measure, and the decision
that actually matters (the correlation identifier) is independent of it.

**Standard-library logging with a formatter.** Rejected: contextual binding would be
manual at every call site, which in practice means it gets skipped.

**Correlating by request timestamp and user ID.** Rejected: ambiguous under concurrency,
and useless once work moves to a queue.

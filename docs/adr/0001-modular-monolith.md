# ADR 0001 — Modular monolith for the core backend

- **Status:** Accepted
- **Date:** 2026-12-18
- **Phase:** 1

## Context

EDITH spans a large domain: identity, tenancy, devices, task execution, agents, RAG,
integrations and voice. The specification lists more than twenty bounded modules. The
obvious temptation is to make each one a service.

At this stage the domain boundaries are hypotheses, not facts. The riskiest decisions
(where the task state machine ends and the agent graph begins, how much of context
management belongs to conversations) will be revised several times. Distributed boundaries
make revision expensive: a moved responsibility becomes an API version, a migration
coordination problem and a deployment ordering problem.

Meanwhile, the parts of the system with genuinely different lifecycles are already obvious:
long-running agent and ingestion work (workers) and code that runs on a user's personal
machine (desktop agent).

## Decision

The core backend is a **modular monolith**: one deployable FastAPI process composed of
bounded modules under `src/edith/modules/`, each with its own entities, repositories and
services, communicating through explicit interfaces.

Two runtimes are separated from the start because the separation is driven by real
constraints rather than by taste:

- `apps/workers` — different lifecycle, different scaling profile, must survive long jobs.
- `apps/desktop_agent` — different machine, different trust level, outbound-only networking.

Module boundaries are maintained strictly enough that extracting a module into a service
later is a packaging change, not a rewrite:

- A module is reached through its public interface, never by importing its internals.
- Domain code depends on ports; infrastructure supplies adapters.
- No module imports FastAPI, Celery or a provider SDK.

## Consequences

**Positive**

- One transaction boundary for operations that must be atomic, notably writing a task row
  and its outbox event together.
- One migration history; no cross-service schema coordination.
- Refactoring a boundary is an import change, not a protocol negotiation.
- Local development is a single process plus two containers.

**Negative**

- Module boundaries depend on discipline. Mitigation: documented dependency rules in
  [component-architecture.md](../architecture/component-architecture.md), and import linting
  once the module graph stabilizes.
- The whole API scales as one unit. Acceptable: the expensive workloads already live in
  workers, which scale independently.
- A memory leak or crash affects every module in the process. Mitigation: bulkheads and
  per-dependency timeouts in Phase 10.

## Alternatives considered

**Microservices from day one.** Rejected. It would multiply the cost of the boundary
revisions we know are coming, and introduce distributed-transaction problems (task +
outbox) that the monolith solves with a single commit.

**Single-package flat application.** Rejected. Without module boundaries the domain would
congeal into shared god-modules, and later extraction would be a rewrite.

**Serverless functions.** Rejected. Persistent device WebSockets and long agent runs fit
poorly with per-invocation execution models.

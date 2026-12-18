# `apps/` — deployable runtimes

Each subdirectory is a composition root: it wires configuration, infrastructure adapters
and domain modules from `src/edith/` into a process that can be started.

| Runtime | Status | Description |
| --- | --- | --- |
| [`api/`](./api) | **Implemented (Phase 1)** | FastAPI application: public REST surface, health endpoints, and later authentication, tasks and WebSockets |
| [`desktop_agent/`](./desktop_agent) | Planned (Phase 3) | Python runtime on the user's machine; connects outbound to the API and executes authorized operations |
| [`workers/`](./workers) | Planned (Phase 6) | Celery workers, one package per queue |

Composition roots may import `edith.core` and `edith.modules.*`. The reverse is never
true: nothing under `src/edith/` imports from `apps/`.

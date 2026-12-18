# E.D.I.T.H. — Component Architecture

> Companion to [system-architecture.md](./system-architecture.md). This document defines
> what each directory owns, what it may import, and where new code belongs.

## 1. Top-level layout

```
EDITH/
├── apps/                  # Deployable runtimes (composition roots)
│   ├── api/app/           # FastAPI application
│   ├── desktop_agent/     # Local runtime (Phase 3+)
│   └── workers/           # Celery workers (Phase 6+)
├── src/edith/             # Importable Python package
│   ├── core/              # Cross-cutting primitives (errors, cache port, correlation)
│   └── modules/           # Bounded domain modules
├── infrastructure/        # Dockerfiles, service configs, Terraform (Phase 10)
├── migrations/            # Alembic environment and revisions
├── tests/                 # unit / integration / contract / security / performance / e2e
├── docs/                  # Architecture, LLD, API, security, ADRs
└── scripts/               # Operational helper scripts
```

### Why `src/edith/modules` instead of a top-level `modules/`

The original sketch placed `modules/` at the repository root. A root-level directory that
is also an import path forces either `sys.path` manipulation or a second packaging root.
Putting the same bounded modules under `src/edith/modules/` keeps one installable package
(`edith`), gives every module a stable dotted path (`edith.modules.devices`), and avoids a
duplicated tree. The module *boundaries* from the specification are preserved exactly.

## 2. Dependency rule

```mermaid
flowchart TB
  Apps[apps_composition_roots]
  Modules[src_edith_modules_domain]
  Core[src_edith_core_primitives]

  Apps --> Modules
  Apps --> Core
  Modules --> Core
```

Allowed:

- `apps/*` may import `edith.core` and `edith.modules.*`.
- `edith.modules.*` may import `edith.core` and sibling modules **through their public
  interface only** (the module's top-level `__init__` or an explicit `ports` module).
- `edith.core` imports nothing from `edith.modules` or `apps`.

Forbidden:

- `edith.core` or `edith.modules.*` importing `fastapi`, `celery`, `anthropic`, `openai`,
  or any other framework/provider SDK. Those belong in adapters inside `apps/*` or in a
  clearly named adapter submodule that the domain reaches through a port.
- Circular imports between modules. If two modules need each other, the shared concept
  belongs in `edith.core` or in a third module both depend on.

## 3. `apps/api` — the FastAPI composition root

```
apps/api/app/
├── main.py              # create_app(); uvicorn entry point
├── config/settings.py   # pydantic-settings; the only place env vars are read
├── core/                # logging setup, error envelope, exception handlers, lifespan
├── database/            # async engine, sessionmaker, declarative Base, mixins
├── dependencies/        # container.py (process-scoped resources) + FastAPI Depends
├── middleware/          # correlation ID, access logging
└── api/v1/              # routers, grouped by resource
```

**`main.py` is a factory, not a module-level app with side effects.** `create_app()`
builds settings, configures logging, registers middleware, mounts routers and attaches a
lifespan that owns the database engine and Redis client. Tests build their own app with
overridden settings; nothing is constructed at import time.

**`dependencies/container.py` is the composition root.** It creates the few genuinely
process-scoped resources — the SQLAlchemy engine, the session factory, the Redis client —
and stores them on `app.state`. Request-scoped objects (sessions, unit of work, services)
are created per request through `Depends`. Process-scoped singletons are acceptable only
for connection pools and stateless clients; never for tenant-, user-, session- or
agent-scoped state.

**Routers are thin.** A router validates input with a Pydantic schema, calls a service,
and maps the result to a response schema. Business rules do not live in `api/v1`.

## 4. `src/edith/core` — cross-cutting primitives

| Module | Contents |
| --- | --- |
| `errors.py` | `EdithError` hierarchy with stable machine-readable codes; the single source of truth for the public error envelope |
| `correlation.py` | Contextvar-backed correlation ID get/set/generate, used by middleware, logging and (later) event publishing |
| `cache.py` | `CachePort` protocol plus `RedisCache` and `InMemoryCache` adapters |

These have no framework dependencies and are exercised directly by unit tests.

## 5. `src/edith/modules` — bounded domain modules

Each module owns its entities, repository interfaces, services and (from Phase 2) its
SQLAlchemy models. The full set, with the phase that brings each to life:

| Module | Owns | Phase |
| --- | --- | --- |
| `identity` | Users, credentials, auth sessions, refresh token rotation | 2 |
| `tenancy` | Organizations, memberships, roles, permissions, tenant context | 2 |
| `devices` | Device registration, pairing, credentials, sessions, capabilities | 3 |
| `conversations` | Conversations, messages, summaries | 7 |
| `context_management` | Token-aware context assembly and budgeting | 7 |
| `memory` | User memories, project memories, retrieval | 7 |
| `intelligence` | Model routing, prompt management, token budgets, cost tracking | 6 |
| `llm_providers` | `LLMProvider` port, registry, OpenAI and Anthropic adapters | 6 |
| `agents` | LangGraph supervisor and specialized agents, checkpoints | 6 |
| `tools` | Tool registry, schemas, risk levels, approval policy metadata | 6 |
| `execution` | Task state machine, steps, events, results | 4 |
| `filesystem` | Filesystem domain operations and scope rules | 4 |
| `integrations` | Integration registry and adapters (Git, GitHub, editors) | 5 |
| `voice` | STT/TTS ports, voice sessions, challenge-response auth | 9 |
| `rag` | Ingestion, chunking, hybrid retrieval, reranking, routing | 8 |
| `multimodal` | Modality-specific parsing, OCR, transcription | 8 |
| `graph` | Entity/relationship extraction, graph retrieval | 8 |
| `events` | Event schemas, transactional outbox, publisher/consumer ports | 6 |
| `security` | Deterministic policy engine, authorization decisions, audit | 2 |
| `approvals` | Approval requests, human-in-the-loop gating | 6 |
| `notifications` | Delivery channels for user-facing notifications | 6 |
| `evaluation` | Retrieval, generation and agent evaluation harnesses | 8 |
| `observability` | Tracing/metrics helpers shared by runtimes | 1 (bootstrap) |

Phase 1 creates each package with a docstring that states its responsibility, its phase
and its boundary rules. They are deliberately empty of logic — an empty package with a
stated contract is honest; a package full of stub classes pretending to be a feature is not.

## 6. `apps/desktop_agent` — local runtime (Phase 3+)

Planned internal structure, each piece a service with a narrow interface:

| Component | Responsibility |
| --- | --- |
| `connection` | Outbound WebSocket, heartbeat, exponential-backoff reconnect |
| `communication` | Framed command/result protocol, acknowledgements, result streaming |
| `device` | Identity, credential storage and rotation, capability reporting |
| `filesystem` | Scoped file operations and content search |
| `terminal` | Sandboxed command execution with streaming and timeouts |
| `process` | Process inspection and lifecycle |
| `applications` | Installed application discovery and launching |
| `indexing` | Local scanning, change detection, local search index |
| `integrations` | Git, GitHub CLI, editor adapters |
| `permissions` | Local enforcement of scopes received from the backend |
| `sandbox` | Isolation for untrusted commands and repositories |

The agent **never** listens on a public port. All connectivity is outbound to the API.

## 7. `apps/workers` — background runtimes (Phase 6+)

One worker package per queue so that a slow or failing workload cannot starve another:
`agent_worker`, `rag_worker`, `indexing_worker`, `embedding_worker`, `event_worker`,
`evaluation_worker`. Workers import the same domain modules as the API and differ only in
their composition root and queue bindings.

## 8. Where new code belongs

| If you are adding... | It goes in... |
| --- | --- |
| A new HTTP endpoint | `apps/api/app/api/v1/<resource>.py` + a service in the owning module |
| A business rule | The owning module under `src/edith/modules/` |
| A third-party integration | A port in the module + an adapter next to it |
| A cross-cutting primitive used by three or more modules | `src/edith/core/` |
| A database table | The owning module's models + an Alembic revision scoped to that domain |
| A background job | `apps/workers/<worker>/` calling into a module service |

If a change needs to touch more than two modules to work, the boundary is wrong. Fix the
boundary rather than widening the imports.

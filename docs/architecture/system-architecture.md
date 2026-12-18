# E.D.I.T.H. — System Architecture

> Status: living document. Phase 1 (core backend foundation) is implemented; everything
> marked **Planned** is designed here but intentionally not built yet.

## 1. What EDITH is

EDITH ("Even Dead, I'm The Hero") is a multi-tenant platform that lets a user drive their
own computer through natural language. A user talks to the EDITH backend; the backend
plans the work with an agent graph, enforces a deterministic authorization policy, and
dispatches concrete operations to a desktop runtime that executes them on the user's
machine and streams results back.

Three independently deployable runtimes make up the system:

| Runtime | Deployment unit | Responsibility |
| --- | --- | --- |
| `apps/api` | Modular monolith (FastAPI) | Public REST + WebSocket surface, authentication, authorization, persistence, task orchestration entry point |
| `apps/workers` | Celery worker processes | Long-running and retryable work: agent runs, document ingestion, embeddings, indexing, evaluation |
| `apps/desktop_agent` | Process on the user's machine | Filesystem, terminal, process, application and project operations. Connects **outbound** to the API |

Shared domain code lives in `src/edith/modules/*` and is imported by all three runtimes.
Nothing in `src/edith/modules` may import FastAPI, Celery, or a specific AI provider SDK.

## 2. Architectural stance

### Modular monolith, not microservices

The core backend is a single deployable process composed of bounded modules with explicit
interfaces. This keeps transactions, migrations and refactoring cheap while the domain is
still moving. Module boundaries are enforced socially (and later by import linting), so
any module can be extracted into its own service without rewriting its callers. See
[ADR 0001](../adr/0001-modular-monolith.md).

Workers and the desktop agent are already separate processes because they have genuinely
different lifecycles, failure modes and trust levels — not because "microservices".

### Ports and adapters

Domain logic depends on interfaces (ports). Infrastructure provides adapters.

```mermaid
flowchart LR
  subgraph domain [Domain_modules]
    Svc[Services_and_entities]
    Port1[CachePort]
    Port2[LLMProviderPort]
    Port3[EventPublisherPort]
    Port4[ObjectStoragePort]
  end
  subgraph adapters [Infrastructure_adapters]
    Redis[RedisCache]
    Anthropic[AnthropicProvider]
    OpenAI[OpenAIProvider]
    Rabbit[RabbitMQPublisher]
    S3[S3Storage]
  end
  Svc --> Port1 --> Redis
  Svc --> Port2 --> Anthropic
  Port2 --> OpenAI
  Svc --> Port3 --> Rabbit
  Svc --> Port4 --> S3
```

Phase 1 ships this pattern concretely for caching: `CachePort` in
`src/edith/modules/observability` consumers, with `RedisCache` and `InMemoryCache`
adapters. The same shape is used for every later integration.

### Trust zones

```mermaid
flowchart TB
  subgraph untrusted [Untrusted_input]
    UserText[User_natural_language]
    LLMOut[LLM_output]
    Docs[Uploaded_documents]
    RepoContent[Repository_contents]
  end
  subgraph control [Deterministic_control_plane]
    AuthN[Authentication]
    AuthZ[Policy_engine]
    Audit[Audit_log]
  end
  subgraph exec [Execution_plane]
    Agent[Desktop_agent]
    Workers[Workers]
  end
  UserText --> control
  LLMOut --> control
  Docs --> control
  RepoContent --> control
  control --> exec
```

The single most important rule: **an LLM never authorizes anything**. Model output is a
*proposal*. Every proposal crosses the deterministic policy engine, which evaluates the
caller's identity, tenant, roles, device scope, tool risk level and approval state before
any side effect happens. This is why the policy engine is a plain Python module with
exhaustive unit tests and no model calls in it.

## 3. Target end-state topology

```mermaid
flowchart TB
  Client[API_clients_and_future_mobile]
  API[apps_api_FastAPI]
  Agent[apps_desktop_agent]
  Workers[apps_workers_Celery]
  PG[(PostgreSQL_source_of_truth)]
  RD[(Redis)]
  MQ[RabbitMQ]
  MV[(Milvus)]
  N4[(Neo4j)]
  S3[(Object_storage)]

  Client -->|HTTPS_and_WSS| API
  Agent -->|outbound_WSS_only| API
  API --> PG
  API --> RD
  API -->|outbox_drain| MQ
  Workers --> MQ
  Workers --> PG
  Workers --> MV
  Workers --> N4
  Workers --> S3
```

Phase 1 implements only the `API -> PostgreSQL` and `API -> Redis` edges.

## 4. Data stores and their roles

| Store | Role | Rule |
| --- | --- | --- |
| PostgreSQL | Source of truth for every durable record | Anything that must survive a restart lives here first |
| Redis | Cache, device presence, rate limits, distributed locks, ephemeral execution state | Never the only copy of anything that matters |
| RabbitMQ (Planned) | Work distribution and domain events | At-least-once; consumers must be idempotent |
| Milvus (Planned) | Dense vector retrieval | Rebuildable from PostgreSQL + object storage |
| Neo4j (Planned) | Knowledge graph for GraphRAG | Rebuildable from PostgreSQL + object storage |
| Object storage (Planned) | Uploaded documents and large artifacts | Presigned direct upload; server never proxies bytes |

Every derived store (Milvus, Neo4j, the local device index) must be reconstructible from
PostgreSQL and object storage. We never let a derived store become authoritative.

## 5. Multi-tenancy

Every tenant-owned row carries an `organization_id`. The rules, enforced from Phase 2
onward and documented now so no later migration violates them:

1. Tenant context is derived from the verified access token, never from a request body or
   query parameter.
2. Repositories accept a tenant context and scope queries with it; there is no "get by id"
   that skips the tenant predicate.
3. PostgreSQL Row-Level Security provides defense in depth beneath the application
   predicate, using a per-session `app.current_organization_id` setting.
4. Cross-tenant access is a security test case, not a code review opinion. See
   `tests/security/`.

## 6. Request and execution lifecycle

Full sequence diagrams live in [data-flow.md](./data-flow.md). The short version:

1. A request arrives with an access token and an optional `X-Correlation-ID`.
2. Middleware assigns or adopts a correlation ID and binds it to the logging context.
3. Authentication resolves a principal; authorization resolves tenant and roles.
4. If the request causes computer work, the API persists a `Task` and returns immediately.
   The HTTP request never stays open for the duration of the work.
5. The agent graph plans, the policy engine authorizes, and approved steps are dispatched
   to the owning device over its existing outbound WebSocket.
6. The device streams progress and results; the API persists them and fans out events over
   the task event WebSocket.

## 7. Reliability posture

- **Timeouts everywhere.** Database, cache, HTTP clients, model calls, terminal commands,
  agent workflows and worker jobs each have an explicit deadline. A missing timeout is a bug.
- **At-least-once, never exactly-once.** Every consumer and every tool is designed to
  tolerate duplicate delivery; idempotency keys are part of the tool contract.
- **Degrade, don't collapse.** Losing Redis costs cache hits and presence accuracy, not
  correctness. Losing a model provider triggers circuit breaking and routing to a fallback.
- **Readiness is honest.** `/health/ready` checks real dependencies and returns 503 when
  they are unreachable, so orchestrators stop sending traffic.

## 8. Deployment path

Phase 1 targets local Docker Compose on Ubuntu. The architecture is AWS-ready without
rewrites:

| Local | AWS equivalent |
| --- | --- |
| `postgres` container | RDS / Aurora PostgreSQL |
| `redis` container | ElastiCache |
| RabbitMQ container (Planned) | Amazon MQ |
| Local object storage adapter (Planned) | S3 |
| Compose service | ECS/EKS service behind an ALB |

Nothing in application code names a cloud provider; storage, messaging and secrets are
reached through ports. `infrastructure/terraform/` is reserved for Phase 10.

## 9. Phase 1 scope as built

Implemented in this repository today:

- FastAPI application factory with explicit lifespan management.
- Validated configuration through `pydantic-settings`, with production-only strictness.
- Async SQLAlchemy 2.0 engine and session factory over `asyncpg`, plus Alembic migrations.
- Redis client with a `CachePort` abstraction and an in-memory adapter for tests.
- Structured JSON logging with correlation IDs propagated through contextvars.
- Uniform error envelope and exception handlers.
- `/health/live`, `/health/ready`, `/api/v1/meta`.
- Docker Compose with PostgreSQL, Redis and the API.
- Unit and integration tests, ruff, mypy, and a GitHub Actions pipeline.

Explicitly **not** built yet: authentication, tenants, devices, tasks, WebSockets,
message broker, workers, LLM providers, agents, RAG. Those are sequenced in the
[implementation roadmap](../lld/implementation-roadmap.md).

# E.D.I.T.H.

**Even Dead, I'm The Hero** — an autonomous, voice-enabled personal computer control
platform.

EDITH lets a user drive their own computer through natural language. The backend plans the
work with an agent graph, enforces a deterministic authorization policy, and dispatches
concrete operations to a desktop runtime that executes them on the user's machine and
streams the results back.

> **Current status: Phase 1 of 10 — core backend foundation.**
> The API, PostgreSQL, Redis, migrations, logging and health probes are implemented and
> tested. Authentication, devices, task execution, agents and RAG are designed but not
> built. See the [implementation roadmap](docs/lld/implementation-roadmap.md).

---

## What exists today

| Capability | Status |
| --- | --- |
| FastAPI application factory with lifespan-managed resources | Implemented |
| Validated configuration with production safety checks | Implemented |
| Async SQLAlchemy 2.0 over `asyncpg`, Alembic migrations | Implemented |
| Redis client behind a `CachePort` abstraction | Implemented |
| Structured JSON logging with correlation IDs | Implemented |
| Uniform error envelope across every failure path | Implemented |
| `/health/live`, `/health/ready`, `/api/v1/meta` | Implemented |
| Docker Compose (PostgreSQL, Redis, API) | Implemented |
| Unit and integration tests, ruff, mypy, CI | Implemented |
| Authentication, tenants, devices, tasks, WebSockets | **Not built** (Phase 2–4) |
| Message broker, workers, LLM providers, agents, RAG | **Not built** (Phase 6–8) |

### Security note

Phase 1 has no authentication. It exposes only non-sensitive health and metadata
endpoints and is intended for local development. **Do not expose this deployment to the
internet.** Authentication, tenancy and the policy engine arrive in Phase 2. See the
[threat model](docs/security/threat-model.md).

---

## Prerequisites

- Python 3.13+
- Docker and Docker Compose
- Linux or macOS (the desktop runtime targets Ubuntu first)

---

## Quick start with Docker Compose

```bash
cp .env.example .env          # adjust if you like; defaults work locally
docker compose up --build -d  # starts postgres, redis and the api
docker compose run --rm migrate   # applies database migrations
```

Then:

```bash
curl -s localhost:8000/health/live  | jq .
curl -s localhost:8000/health/ready | jq .
curl -s localhost:8000/api/v1/meta  | jq .
open http://localhost:8000/docs
```

Shut down with `docker compose down` (add `-v` to discard the database volume).

Migrations run as a deliberate step rather than on application startup. Running them
automatically makes a rolling deployment race itself, with several replicas attempting the
same migration at once.

---

## Local development without Docker

PostgreSQL and Redis still run in containers; the API runs on the host for fast reloads.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

docker compose up -d postgres redis

# Point the app at the containers on localhost
export EDITH_DATABASE_URL="postgresql+asyncpg://edith:edith@localhost:5432/edith"
export EDITH_REDIS_URL="redis://localhost:6379/0"

alembic upgrade head
uvicorn apps.api.app.main:create_app --factory --reload
```

---

## Tests and quality gates

```bash
pytest -m "not integration"   # unit tests only; no services required
pytest                        # full suite; needs PostgreSQL and Redis
ruff check . && ruff format --check .
mypy
```

Integration tests talk to real PostgreSQL and Redis. They read `EDITH_DATABASE_URL` and
`EDITH_REDIS_URL` and skip themselves when those services are unreachable, so a unit-only
run never fails for want of a container.

| Suite | Contents |
| --- | --- |
| `tests/unit/` | Settings validation, errors, correlation, cache, health logic |
| `tests/integration/` | Real PostgreSQL and Redis through the readiness endpoint |
| `tests/contract/`, `security/`, `performance/`, `e2e/` | Reserved for later phases |

---

## Repository layout

```
apps/            Deployable runtimes
  api/           FastAPI application (Phase 1)
  desktop_agent/ Local runtime (Phase 3)
  workers/       Celery workers (Phase 6)
src/edith/       Importable package
  core/          Cross-cutting primitives: errors, correlation, cache port
  modules/       Bounded domain modules
infrastructure/  Dockerfiles, service configs, Terraform
migrations/      Alembic environment and revisions
tests/           unit / integration / contract / security / performance / e2e
docs/            Architecture, LLD, API, security, ADRs
```

The dependency rule: `apps/` may import `edith.*`; `edith.modules.*` may import
`edith.core`; `edith.core` imports neither. Nothing under `src/edith/` imports FastAPI,
Celery or an AI provider SDK.

---

## Configuration

Every variable the application reads is prefixed `EDITH_`. See
[`.env.example`](.env.example) for the full list with defaults.

| Variable | Purpose |
| --- | --- |
| `EDITH_APP_ENV` | `development`, `staging` or `production` |
| `EDITH_DATABASE_URL` | PostgreSQL DSN; must use the `postgresql+asyncpg://` driver |
| `EDITH_REDIS_URL` | Redis DSN |
| `EDITH_LOG_LEVEL` / `EDITH_LOG_FORMAT` | Logging verbosity and rendering (`json`, `console`, `auto`) |
| `EDITH_SECRET_KEY` | Token signing key; used from Phase 2 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Optional. Unset disables telemetry export entirely |

The application refuses to start in `production` while the secret key is the development
placeholder, debug is enabled, or the database URL points at localhost. These are the
settings that are harmless locally and dangerous in production, so the check lives in code
rather than in a deployment checklist.

---

## Observability

Every request carries a correlation ID, adopted from an inbound `X-Correlation-ID` header
or generated at the edge, bound to the logging context, echoed on the response, and
included in every error body. It is the identifier that will later stitch together an API
request, an agent run, queue messages and desktop executions.

OpenTelemetry export is configured through standard `OTEL_*` environment variables and is a
no-op when no endpoint is set, so local development and CI need no collector. Dashboards
and the Langfuse and Sentry integrations arrive in Phase 10.

---

## Documentation

| Document | Contents |
| --- | --- |
| [System architecture](docs/architecture/system-architecture.md) | Runtimes, trust zones, data stores, deployment path |
| [Component architecture](docs/architecture/component-architecture.md) | Directory ownership, dependency rules, where new code goes |
| [Data flow](docs/architecture/data-flow.md) | Request lifecycle, task execution, device connection, ingestion |
| [Implementation roadmap](docs/lld/implementation-roadmap.md) | Phases 1–10 with exit criteria |
| [Database design](docs/lld/database-design.md) | Conventions, RLS, migration policy, schema by phase |
| [Device communication](docs/lld/device-communication.md) | Pairing, session lifecycle, frame protocol |
| [Task execution](docs/lld/task-execution.md) | State machine, budgets, idempotency, cancellation |
| [Agent orchestration](docs/lld/agent-orchestration.md) | Supervisor graph, checkpoints, loop control |
| [RAG architecture](docs/lld/rag-architecture.md) | Ingestion, hybrid retrieval, GraphRAG, evaluation |
| [Threat model](docs/security/threat-model.md) | Assets, trust boundaries, STRIDE analysis |
| [Authorization model](docs/security/authorization-model.md) | Principals, RBAC/ABAC, tool policy, approvals |
| [API design](docs/api/api-design.md) | Conventions, error codes, implemented and planned endpoints |
| [ADRs](docs/adr/README.md) | Recorded decisions and the alternatives rejected |

---

## Engineering principles

1. **Model output is untrusted.** An LLM proposes; a deterministic policy engine
   authorizes. Nothing executes because a model concluded it was safe.
2. **PostgreSQL is the source of truth.** Milvus, Neo4j, Redis and local indexes are
   derived and must be rebuildable.
3. **At-least-once, never exactly-once.** Consumers are idempotent and tolerate duplicates.
4. **Every external call has a timeout.** A missing timeout is a bug.
5. **Tenant context comes from verified credentials**, never from a request payload.
6. **A feature is complete** when it is implemented, persisted, authorized, error-handled
   and tested — not when it returns plausible JSON.

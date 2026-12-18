# E.D.I.T.H. — Implementation Roadmap

Ten phases. A phase is complete only when its implementation, persistence, validation,
authorization, error handling and tests all work. Partial work does not unlock the next
phase when the current one is fundamentally broken.

| Phase | Theme | Status |
| --- | --- | --- |
| 1 | Core backend foundation | **Complete** |
| 2 | Identity and multi-tenancy | Not started |
| 3 | Desktop agent communication | Not started |
| 4 | Local computer execution | Not started |
| 5 | Git and coding integrations | Not started |
| 6 | AI intelligence and agents | Not started |
| 7 | Conversation and memory | Not started |
| 8 | Advanced RAG | Not started |
| 9 | Voice | Not started |
| 10 | Production hardening | Not started |

---

## Phase 1 — Core backend foundation (Complete)

**Delivered**

- Monorepo layout, `pyproject.toml`, pinned tooling (ruff, mypy, pytest).
- `create_app()` factory with lifespan-managed resources.
- `pydantic-settings` configuration with production strictness and no secrets in the repo.
- Async SQLAlchemy 2.0 engine/session over `asyncpg`; declarative `Base`; `TimestampMixin`
  and `UUIDPrimaryKeyMixin`.
- Alembic environment wired to the application settings; bootstrap revision enabling
  `pgcrypto` and `citext`.
- Redis client plus `CachePort` with Redis and in-memory adapters.
- Structured JSON logging, correlation-ID middleware, access logging, uniform error envelope.
- `/health/live`, `/health/ready`, `/api/v1/meta`.
- Docker Compose: PostgreSQL 16, Redis 7, API with healthcheck-gated startup.
- Unit and integration tests; GitHub Actions running lint, typecheck and tests.

**Exit criteria met:** migrations apply, the app starts, readiness reflects real dependency
state, the suite is green.

---

## Phase 2 — Identity and multi-tenancy

**Build**

- Modules: `identity`, `tenancy`, `security`.
- Tables: `users`, `organizations`, `memberships`, `roles`, `permissions`, `auth_sessions`,
  `audit_logs`.
- Argon2 password hashing; JWT access tokens; refresh token rotation with reuse detection.
- `TenantContext` derived exclusively from the verified token, threaded through every
  repository call.
- RBAC roles (Owner, Administrator, Developer, Viewer) plus attribute conditions; a
  permission *registry*, not permission strings scattered through handlers.
- PostgreSQL Row-Level Security policies keyed on `app.current_organization_id`.
- Audit logging for every privileged action.
- Endpoints: `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/audit-logs`.

**Exit criteria**

Cross-tenant access is impossible through the API, proven by `tests/security/` cases that
attempt it directly against repositories and endpoints. Refresh token reuse revokes the
family. RLS blocks a raw query that forgets the tenant predicate.

**Migrations:** one revision for identity, one for tenancy, one for audit — scoped by domain.

---

## Phase 3 — Desktop agent communication

**Build**

- Module `devices`; tables `devices`, `device_sessions`, `device_credentials`,
  `device_capabilities`.
- `apps/desktop_agent` runtime: connection manager, heartbeat, exponential-backoff
  reconnect with jitter, graceful shutdown.
- Pairing flow with short-lived codes; short-lived device credentials with rotation and
  revocation.
- WebSocket endpoint `/ws/v1/devices/{device_id}` authenticating the device principal — a
  principal distinct from a user token, so an API client cannot impersonate a device.
- Versioned command/result frame protocol with acknowledgements.
- Redis-backed presence with TTL; `device.connected` / `device.disconnected` events.

**Exit criteria**

The backend can state, for any device: owner, tenant, capabilities, online status and
current task. Revoking a device terminates its live session.

---

## Phase 4 — Local computer execution

**Build**

- Desktop agent services: filesystem, terminal, process, application, project discovery,
  local indexing.
- Scope configuration with deny-by-default sensitive paths (credential stores, browser
  profiles, key material, password databases).
- Terminal execution with argument-safe subprocess handling, streaming output, timeouts,
  cancellation, and no unrestricted root.
- Module `execution`: task state machine, `tasks`, `task_steps`, `task_events`,
  `task_results`, `execution_logs`.
- Task endpoints and `/ws/v1/tasks/{task_id}/events`.

**Exit criteria**

The acceptance-criteria walkthrough runs end to end: an approved command executes on the
device, logs stream, the exit code is captured, the result is persisted and auditable.

---

## Phase 5 — Git and coding integrations

**Build**

- Module `integrations` with an adapter registry: Git CLI, GitHub API, GitHub CLI, Claude
  Code, Cursor, VS Code — each declaring the capabilities it actually supports.
- GitHub App installation tokens; credentials never reach a prompt.
- Pre-push pipeline: branch check, status, diff, secret scan, remote check, branch policy,
  risk-based approval, execute, verify remote result.

**Exit criteria**

A push performed by EDITH is preceded by a recorded secret scan and an approval decision,
and the remote result is verified rather than assumed.

---

## Phase 6 — AI intelligence and agents

**Build**

- `llm_providers`: `LLMProvider` port (generate, stream, structured, tools, usage,
  metadata, health), OpenAI and Anthropic adapters, registry.
- `intelligence`: model configuration from validated config and database records, model
  router (complexity, context window, tool support, multimodality, latency, cost,
  availability), prompt manager, token budget manager, cost tracking.
- `agents`: LangGraph supervisor plus intent, planning, computer control, coding, terminal,
  filesystem, git, RAG, memory and verification agents, with checkpointing, step/cost/time
  budgets, cancellation, and human-in-the-loop interrupts.
- `tools`: registry entries declaring schema, permissions, risk, timeout, tenancy, device
  requirement, idempotency and approval policy.
- `events`: versioned schemas, transactional outbox, idempotent consumers, DLQs.
- `approvals`: approval records and gating.
- RabbitMQ + Celery workers per queue.

**Exit criteria**

A natural-language instruction produces a planned, authorized, budget-bounded execution
whose every tool call was authorized by the policy engine, not by the model.

---

## Phase 7 — Conversation and memory

**Build**

- `conversations`, `context_management`, `memory` modules and their tables.
- Context assembly: system instructions, recent turns, summary, user and project memories,
  retrieval results, active task context, tool definitions, agent state — under a token budget.
- Sliding window, automatic summarization, compaction, conversation checkpointing.

**Exit criteria**

Context never exceeds the target model's window, history is never blindly resent, and
durable conversation history is separate from agent execution checkpoints.

---

## Phase 8 — Advanced RAG

**Build**

- Ingestion pipeline (presigned upload, validation, scanning, extraction, OCR/transcription,
  parent-child chunking, entity extraction, embedding, vector and graph indexing, metadata).
- Hybrid retrieval: dense + BM25 + RRF + metadata filters + reranking.
- GraphRAG over Neo4j; multimodal parsing; agentic retrieval routing.
- `evaluation` module: Precision@K, Recall@K, Hit Rate, MRR, NDCG, faithfulness, relevancy,
  correctness, context precision/recall, plus agent metrics.

**Exit criteria**

Retrieval enforces tenant and document-level permissions on every path, the router avoids
running every technique for every query, and golden datasets catch regressions when
prompts, models, chunking or retrieval settings change.

---

## Phase 9 — Voice

**Build**

- STT/TTS ports, voice session management, audio streaming, local wake-word support.
- Challenge-response voice authentication with replay protection, rate limiting,
  device-bound credentials and short-lived sessions.

**Exit criteria**

Voice is an authentication *factor* layered on normal authorization, never a replacement.
No raw recordings or biometric templates are retained without explicit consent and a
documented retention policy.

---

## Phase 10 — Production hardening

**Build**

- Circuit breakers, bulkheads, retries with jitter, provider fallback, graceful degradation,
  distributed locks, request deduplication.
- Full observability stack: OpenTelemetry, Prometheus, Grafana, Langfuse, Sentry.
- Performance and security test suites, backup and recovery, CI/CD, Terraform.

**Exit criteria**

A deployment candidate with documented runbooks, measured latency budgets and verified
restore procedures.

---

## Cross-phase invariants

These hold from Phase 1 and are regression-tested as the system grows:

1. Tenant context comes from verified credentials, never from client-supplied identifiers.
2. Model output is untrusted input; authorization is deterministic.
3. Every durable fact is in PostgreSQL; derived stores are rebuildable.
4. Every external call has a timeout; every consumer tolerates duplicates.
5. No secrets in source, logs, prompts or API responses.
6. A feature is done when it is implemented, persisted, authorized, error-handled and tested.

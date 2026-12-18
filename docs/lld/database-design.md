# E.D.I.T.H. — Database Design

> **Ownership:** Phase 1 establishes conventions and the migration mechanism. Table
> definitions arrive with the phase that owns them; this document grows alongside.

## 1. Conventions

These apply to every table in the system.

| Convention | Rule |
| --- | --- |
| Primary key | `uuid` named `id`, generated application-side (`uuid4`) |
| Timestamps | `created_at` and `updated_at`, `timestamptz`, server defaults, non-null |
| Tenant ownership | Every tenant-owned table has `organization_id uuid NOT NULL` referencing `organizations(id)` |
| Naming | Snake case; tables plural; foreign keys `<singular>_id` |
| Soft delete | Avoided by default. Used only where audit or recovery requires it, with a partial unique index excluding deleted rows |
| Enums | PostgreSQL native enums for closed, stable sets (task status); `text` with a check constraint for sets still in flux |
| Flexible metadata | `jsonb` for genuinely open-ended attributes only — never as a substitute for columns that are queried or constrained |

### Tenant-aware constraints

Uniqueness that is logically per-tenant must be declared per-tenant:

```sql
-- Wrong: globally unique, leaks tenant existence and blocks legitimate reuse
UNIQUE (name)

-- Right
UNIQUE (organization_id, name)
```

Foreign keys between tenant-owned tables are paired with a check that both rows share an
`organization_id`, enforced either by composite foreign keys or by RLS policies.

### Row-Level Security (Phase 2)

Tenant-owned tables enable RLS with a policy keyed on a per-session setting:

```sql
ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON <table>
  USING (organization_id = current_setting('app.current_organization_id')::uuid);
```

The session variable is set from the verified token at the start of each transaction. This
is defense in depth beneath the application-level tenant predicate, not a replacement for it.

## 2. Migrations

- Alembic, one revision per logical change, scoped to a domain boundary. Creating every
  table in the system in one revision is explicitly rejected.
- Revisions are reversible wherever reversal is meaningful.
- Data migrations are separate from schema migrations.
- Migrations run as a deliberate step (`alembic upgrade head`), never automatically on
  application startup, so a rolling deploy cannot race itself.

### Current revisions

| Revision | Contents |
| --- | --- |
| `0001_bootstrap` | Enables `pgcrypto` and `citext`. No tables; proves the migration path end to end |

## 3. Planned schema by phase

Column-level definitions land with their phase. The ownership map:

### Phase 2 — Identity, tenancy, security

`users`, `organizations`, `memberships`, `roles`, `permissions`, `auth_sessions`,
`audit_logs`.

Notes recorded now: email uses `citext` for case-insensitive uniqueness; password hashes
are Argon2id and never leave the identity module; refresh tokens are stored hashed with a
family identifier so reuse detection can revoke a whole lineage; `audit_logs` is
append-only and carries principal, tenant, device, correlation ID and policy decision.

### Phase 3 — Devices

`devices`, `device_sessions`, `device_credentials`, `device_capabilities`.

Device credentials are stored hashed with an expiry and a revocation timestamp. A device
session row exists per connection, closed on disconnect, which makes connection history
auditable independently of Redis presence.

### Phase 4 — Execution and projects

`tasks`, `task_steps`, `task_events`, `task_results`, `execution_logs`, `approvals`,
`projects`, `project_files`, `project_dependencies`.

`tasks.status` is a native enum covering the state machine in
[task-execution.md](./task-execution.md). `task_events` is append-only and is the
authoritative progress history; WebSocket delivery is a projection of it, not the record.

### Phase 6 — AI, tools, events

`llm_providers`, `model_configs`, `agent_definitions`, `agent_runs`, `agent_steps`,
`agent_checkpoints`, `tools`, `tool_permissions`, `tool_execution_logs`, `outbox_events`,
`processed_events`.

`outbox_events` is written in the same transaction as the domain change it announces.
`processed_events` gives consumers an idempotency ledger, since delivery is at-least-once.

### Phase 7 — Conversations and memory

`conversations`, `messages`, `conversation_summaries`, `conversation_memory`,
`user_memories`, `project_memories`.

Durable conversation history is kept separate from agent execution checkpoints: the former
is user-facing and long-lived, the latter is machine state that can be pruned.

### Phase 8 — Knowledge and graph

`documents`, `document_versions`, `document_chunks`, `ingestion_jobs`, `entities`,
`relationships`, `graph_sources`.

PostgreSQL holds metadata and chunk text; Milvus holds vectors keyed by chunk ID; Neo4j
holds the graph. Both derived stores are rebuildable from these tables plus object storage.

### Phase 5 — Integrations

`integrations`, `integration_credentials`. Credential material is encrypted at rest and
referenced by name; it is resolved by host code and never placed in a prompt.

## 4. Indexing and performance

- Every foreign key is indexed.
- Tenant-scoped query paths get a composite index leading with `organization_id`.
- Append-only, time-ordered tables (`task_events`, `audit_logs`) are indexed on
  `(organization_id, created_at DESC)` and are partitioning candidates once volume warrants.
- `jsonb` columns get GIN indexes only where they are actually filtered.
- Connection pooling is configured per runtime; the API and each worker size their pools
  independently against the database's connection limit.

## 5. Transactions

- One unit of work per request, committed explicitly by the handler.
- Services do not commit on behalf of a caller that owns a larger unit of work.
- A domain write and its outbox event always share a transaction.
- Long external calls (model providers, device round trips) never happen inside an open
  database transaction.

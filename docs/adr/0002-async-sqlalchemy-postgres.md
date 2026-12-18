# ADR 0002 — Async SQLAlchemy 2.0 over PostgreSQL as the source of truth

- **Status:** Accepted
- **Date:** 2026-12-18
- **Phase:** 1

## Context

EDITH's workload is almost entirely IO-bound: database queries, Redis round trips, model
provider calls measured in seconds, object storage, and long-lived WebSocket connections
to desktop agents. Very little of it is CPU-bound.

The system also needs genuine relational guarantees. The transactional outbox pattern
requires writing a domain row and its event in one commit. Tenant isolation requires
foreign keys, composite uniqueness and Row-Level Security. Task state transitions require
consistency under concurrency. These are not "nice to have" — they are the correctness
backbone of a system that runs commands on someone's computer.

Several later features also want PostgreSQL specifically: RLS for tenant isolation,
`citext` for case-insensitive email uniqueness, JSONB for flexible metadata alongside
relational modeling, and full-text search as a BM25 fallback.

## Decision

- **PostgreSQL is the single source of truth.** Every durable fact is written there first.
  Milvus, Neo4j, Redis and local device indexes are derived stores and must be rebuildable
  from PostgreSQL and object storage.
- **SQLAlchemy 2.0 in async mode with `asyncpg`.** Typed declarative mapping
  (`Mapped[...]` / `mapped_column`), `AsyncSession`, explicit transaction boundaries.
- **Alembic for migrations**, with revisions scoped to domain boundaries rather than one
  revision creating every table in the system.
- **Sessions are request-scoped**, provided through FastAPI dependencies. The engine and
  session factory are process-scoped and owned by the application lifespan.

Transaction policy: a request handler opens one transaction per unit of work and commits
explicitly. Services never commit on behalf of a caller that owns a larger unit of work;
this keeps the Unit of Work pattern coherent when Phase 2 introduces it formally.

## Consequences

**Positive**

- A single commit can write a task and its outbox event, which is what makes
  at-least-once event delivery honest.
- Async IO keeps WebSocket fan-out and slow provider calls from consuming a thread each.
- Typed ORM models catch field and relationship mistakes at check time rather than at runtime.
- RLS gives defense in depth under the application's tenant predicate.

**Negative**

- Async SQLAlchemy has sharper edges than the sync API: lazy loading does not work
  implicitly, so relationships must be loaded explicitly with `selectinload` or equivalent.
  Accepted, and documented for contributors.
- Any genuinely CPU-bound work (parsing, embedding, OCR) must go to workers rather than run
  inline in the event loop. That is already the design.
- Alembic's async environment needs `run_sync` plumbing. One-time cost, done in Phase 1.

## Alternatives considered

**Sync SQLAlchemy with a thread pool.** Simpler semantics, but every concurrent WebSocket
and slow model call would occupy a worker thread. Rejected for a workload this IO-heavy.

**An async-native ORM (e.g. Tortoise) or raw asyncpg.** Rejected: SQLAlchemy 2.0 has the
strongest typing story, the most mature migration tooling, and escape hatches to raw SQL
where we need them.

**MySQL.** Rejected: no Row-Level Security, weaker JSON indexing, and no equivalent to the
PostgreSQL extension ecosystem we expect to use.

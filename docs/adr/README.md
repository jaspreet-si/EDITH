# Architecture Decision Records

Each ADR records one decision: the context that forced it, the decision itself, the
consequences accepted, and the alternatives rejected with reasons.

An ADR is immutable once accepted. A later decision that changes it gets a new record which
supersedes the old one; the old record stays so the reasoning history is intact.

| ADR | Title | Status |
| --- | --- | --- |
| [0001](./0001-modular-monolith.md) | Modular monolith for the core backend | Accepted |
| [0002](./0002-async-sqlalchemy-postgres.md) | Async SQLAlchemy 2.0 over PostgreSQL as the source of truth | Accepted |
| [0003](./0003-correlation-and-observability-bootstrap.md) | Correlation IDs and a minimal observability bootstrap | Accepted |

## Template

```markdown
# ADR NNNN — Title

- **Status:** Proposed | Accepted | Superseded by ADR-XXXX
- **Date:** YYYY-MM-DD
- **Phase:** N

## Context
What forces this decision. Constraints, not preferences.

## Decision
What we are doing, stated plainly.

## Consequences
What this buys, and what it costs. Both are required.

## Alternatives considered
What was rejected and why.
```

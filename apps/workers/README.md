# `workers` — background runtimes

**Phase 6.** Not implemented. The subdirectories are placeholders so the queue topology is
visible in the tree; there is no runnable code here yet.

## Why separate workers

One worker package per queue, so a slow or failing workload cannot starve an unrelated
one. Document ingestion stalling on a 400-page PDF must not delay an agent run, and an
embedding provider outage must not block filesystem indexing. This is bulkhead isolation
at the process level.

| Worker | Queue | Workload |
| --- | --- | --- |
| `agent_worker/` | `agent.tasks` | LangGraph supervisor runs, planning, tool orchestration |
| `rag_worker/` | `rag.ingestion` | Document validation, scanning, extraction, OCR, chunking |
| `indexing_worker/` | `indexing.filesystem` | Device index synchronization and project analysis |
| `embedding_worker/` | `embeddings` | Embedding generation and vector upserts |
| `event_worker/` | `events` | Outbox drain, domain event fan-out, notifications |
| `evaluation_worker/` | `evaluation` | Retrieval, generation and agent evaluation runs |

## Shared rules

- Workers import the same domain modules as the API. They differ only in composition root
  and queue bindings; business rules are never duplicated into a worker.
- Delivery is at-least-once. Every consumer is idempotent and records processed message
  identifiers in `processed_events`.
- Retries use exponential backoff with jitter, with a dead-letter queue as the terminus.
- Every job has an execution deadline. A job without a timeout is a bug.
- Shutdown is graceful: stop accepting new work, finish or requeue in-flight work, then
  exit.
- A worker holds no ambient authority. It acts on behalf of the task it is processing,
  using the authorization decision recorded when that task was planned.

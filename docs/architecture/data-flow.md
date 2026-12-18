# E.D.I.T.H. — Data Flow

> Flows marked **Phase 1** are implemented. The rest are the designed target and are
> recorded here so later phases do not have to re-litigate the shape.

## 1. HTTP request lifecycle (Phase 1)

Every request passes through the same deterministic pipeline before any handler runs.

```mermaid
sequenceDiagram
  participant C as Client
  participant M as CorrelationMiddleware
  participant L as AccessLogMiddleware
  participant R as Router
  participant S as Service
  participant DB as PostgreSQL

  C->>M: HTTP request (optional X-Correlation-ID)
  M->>M: adopt or generate correlation id, bind to contextvar
  M->>L: next
  L->>R: next
  R->>S: validated input
  S->>DB: scoped query inside a transaction
  DB-->>S: rows
  S-->>R: domain result
  R-->>L: response model
  L->>L: emit structured access log with duration
  L-->>M: response
  M->>M: set X-Correlation-ID response header
  M-->>C: HTTP response
```

The correlation ID is the thread that stitches together an API request, the agent run it
triggers, the queue messages it emits, the desktop executions it causes, and the log lines
each of those produced. It is generated once at the edge and propagated everywhere.

### Error flow

Any exception is converted to one envelope shape, so clients parse errors exactly once:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "correlation_id": "0f1c...",
    "details": { "fields": [] }
  }
}
```

`EdithError` subclasses carry their own stable `code` and HTTP status. Unexpected
exceptions are logged with a stack trace and returned as `internal_error` with no internal
detail leaked to the caller.

## 2. Readiness check (Phase 1)

```mermaid
sequenceDiagram
  participant K as Orchestrator
  participant A as API
  participant DB as PostgreSQL
  participant RD as Redis

  K->>A: GET /health/ready
  par dependency probes with timeouts
    A->>DB: SELECT 1
    DB-->>A: ok / error / timeout
  and
    A->>RD: PING
    RD-->>A: PONG / error / timeout
  end
  alt all dependencies healthy
    A-->>K: 200 {"status":"ready", checks:[...]}
  else any dependency unhealthy
    A-->>K: 503 {"status":"not_ready", checks:[...]}
  end
```

`/health/live` deliberately touches no dependency: liveness answers "is this process
wedged", not "is the database up". Conflating the two causes restart storms when a shared
dependency blips.

## 3. Natural-language task execution (Planned, Phases 4–6)

The end-to-end flow the acceptance criteria describe ("find my Nexora project and run the
backend"):

```mermaid
sequenceDiagram
  participant U as User
  participant API as API
  participant DB as PostgreSQL
  participant MQ as RabbitMQ
  participant W as AgentWorker
  participant POL as PolicyEngine
  participant D as DesktopAgent

  U->>API: POST /api/v1/tasks {instruction, device_id}
  API->>DB: insert Task(CREATED) + outbox event (one transaction)
  API-->>U: 202 {task_id}
  Note over U,API: HTTP returns immediately; progress arrives over WebSocket
  API->>MQ: drain outbox -> task.created
  MQ->>W: deliver
  W->>DB: Task -> UNDERSTANDING -> PLANNING
  W->>W: supervisor graph builds an execution plan
  W->>POL: authorize(plan steps, principal, tenant, device)
  alt approval required by risk policy
    W->>DB: Task -> AWAITING_APPROVAL + Approval row
    U->>API: POST /api/v1/tasks/{id}/approve
    API->>DB: Approval granted, Task -> QUEUED
  else auto-approved
    W->>DB: Task -> QUEUED
  end
  W->>D: dispatch step over existing outbound WebSocket
  D->>D: local permission check, sandboxed execution
  D-->>W: ack, streamed stdout/stderr, exit code
  W->>DB: persist TaskStep results + ExecutionLog
  W->>DB: Task -> VERIFYING -> COMPLETED
  W-->>U: events streamed via /ws/v1/tasks/{id}/events
```

Load-bearing properties of this flow:

1. **The HTTP request never owns the work.** A task outlives the request that created it,
   survives API restarts, and is resumable.
2. **The task row and the outbox event are written in one transaction.** There is no window
   where a task exists but was never announced, or an event announces a task that rolled back.
3. **Authorization happens after planning and before dispatch**, in deterministic code. The
   model proposes; the policy engine disposes.
4. **Dispatch rides the device's existing outbound connection.** The backend never dials
   into a user's machine.

## 4. Device connection (Planned, Phase 3)

```mermaid
sequenceDiagram
  participant D as DesktopAgent
  participant API as API
  participant DB as PostgreSQL
  participant RD as Redis

  D->>API: POST /devices/pair {pairing_code}
  API->>DB: verify code, create DeviceCredential (short-lived)
  API-->>D: device credential
  D->>API: WSS /ws/v1/devices/{device_id} with credential
  API->>DB: verify credential, tenant and ownership
  API->>DB: insert DeviceSession
  API->>RD: set presence key with TTL
  loop heartbeat
    D->>API: heartbeat
    API->>RD: refresh presence TTL
  end
  Note over API,RD: TTL expiry marks the device offline without a cleanup job
  D->>API: close / network loss
  API->>DB: close DeviceSession, emit device.disconnected
```

Presence lives in Redis because it is ephemeral and high-churn; session history lives in
PostgreSQL because it is auditable. Losing Redis degrades presence accuracy, not identity.

## 5. Document ingestion (Planned, Phase 8)

```mermaid
flowchart LR
  Client[Client] -->|request upload url| API
  API -->|presigned url| Client
  Client -->|PUT bytes| S3[(Object_storage)]
  S3 -->|storage event| MQ[RabbitMQ]
  MQ --> W[rag_worker]
  W --> Validate[validate_and_scan]
  Validate --> Extract[extract_and_ocr]
  Extract --> Chunk[parent_child_chunking]
  Chunk --> Embed[embeddings]
  Embed --> Vector[(Milvus)]
  Chunk --> Entities[entity_extraction]
  Entities --> Graph[(Neo4j)]
  W --> PG[(PostgreSQL_metadata)]
```

Document bytes never pass through the API process. The API only mints presigned URLs and
records metadata, which keeps request latency flat and avoids memory pressure from large
uploads.

## 6. Local device indexing (Planned, Phase 4)

Local index data stays local. The desktop agent scans authorized scopes, hashes content,
detects changes and maintains a local search index. Only the specific content required for
an authorized operation is transmitted to the backend, and never to a model provider
without that same authorization. The backend stores *pointers and metadata*, not a mirror
of the user's disk.

## 7. Correlation across boundaries

| Boundary | How correlation travels |
| --- | --- |
| HTTP | `X-Correlation-ID` request and response header |
| Logs | Bound contextvar, emitted on every structured log line |
| Queue messages (Planned) | `correlation_id` and `causation_id` in the event envelope |
| Device protocol (Planned) | Field on every command and result frame |
| Model calls (Planned) | Trace attribute on the Langfuse/OTEL span |

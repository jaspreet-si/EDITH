# E.D.I.T.H. — Task Execution

> **Ownership:** Phase 4, extended in Phase 6. Designed in Phase 1.

## 1. Why tasks exist

Any user request that causes a computer operation becomes a persistent `Task`. A task
outlives the HTTP request that created it, survives an API restart, is resumable, is
cancellable, and is auditable after the fact.

The alternative — doing the work inside the request — fails for a system like this: a
dependency install or a test run can take minutes, a device can be offline, an approval can
be pending for hours, and the operator still needs a record of what ran and what it
returned.

## 2. State machine

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> UNDERSTANDING
  UNDERSTANDING --> PLANNING
  PLANNING --> AWAITING_APPROVAL: policy requires approval
  PLANNING --> QUEUED: auto approved
  AWAITING_APPROVAL --> QUEUED: approved
  AWAITING_APPROVAL --> CANCELLED: rejected
  QUEUED --> EXECUTING
  EXECUTING --> VERIFYING
  EXECUTING --> RETRYING: retryable failure
  EXECUTING --> NEEDS_INTERVENTION: device unreachable or unsafe
  RETRYING --> EXECUTING
  RETRYING --> FAILED: retry budget exhausted
  VERIFYING --> COMPLETED
  VERIFYING --> RETRYING: verification failed and retryable
  VERIFYING --> FAILED
  EXECUTING --> CANCELLED: cancellation requested
  QUEUED --> CANCELLED
  NEEDS_INTERVENTION --> QUEUED: operator resolves
  COMPLETED --> [*]
  FAILED --> [*]
  CANCELLED --> [*]
```

Transitions are performed by a single state-machine service with explicit legality rules.
An illegal transition raises rather than silently correcting itself, because a task that
quietly skips `AWAITING_APPROVAL` is a security incident, not a glitch.

## 3. Entities

| Entity | Role |
| --- | --- |
| `Task` | The unit of intent: instruction, plan, status, budgets, deadline, result |
| `TaskStep` | One planned step with its tool, arguments, authorization decision and outcome |
| `TaskEvent` | Append-only progress history; the authoritative record behind the event stream |
| `TaskResult` | Terminal outcome and structured summary |
| `Approval` | A human decision gating one or more steps |
| `ExecutionLog` | Captured stdout/stderr and exit codes from device execution |

Every task carries: task ID, tenant ID, user ID, device ID, conversation ID, execution
plan, requested permissions, current status, retry count, execution deadline, result and
timestamps.

One task may span multiple agent runs and many tool executions.

## 4. Execution flow

1. The API persists the task and its `task.created` outbox event in one transaction, then
   returns `202` with the task ID.
2. The outbox drainer publishes the event; an agent worker consumes it.
3. The supervisor graph understands the instruction and produces a plan of steps.
4. The policy engine authorizes each step deterministically. Steps requiring approval move
   the task to `AWAITING_APPROVAL` and create `Approval` rows.
5. Authorized steps are dispatched to the owning device over its existing connection, one
   at a time or in declared-parallel groups.
6. The device acknowledges, streams progress, and reports a terminal result per step.
7. The verification stage checks the actual outcome against the step's success criteria —
   for a server start, that means probing the port rather than trusting that the process
   launched.
8. The task reaches `COMPLETED` or `FAILED`, writes its result, and emits a terminal event.

## 5. Budgets and deadlines

Every task carries hard limits, all enforced in deterministic code:

- Maximum steps.
- Maximum wall-clock time (the execution deadline).
- Maximum model cost.
- Maximum retries per step and per task.

Exceeding any limit terminates the task with a recorded reason. These exist specifically so
a hijacked or looping plan stops on its own.

## 6. Idempotency and retries

Delivery is at-least-once, so a step may be dispatched more than once.

- Each step carries an idempotency key. The device keeps a short-lived ledger of completed
  command IDs and returns the prior result instead of re-executing.
- Tools declare whether they are idempotent. Non-idempotent tools (`git push`,
  `delete_file`) are never retried automatically; they move to `NEEDS_INTERVENTION`.
- Retries use exponential backoff with jitter.

## 7. Cancellation versus timeout

These are deliberately distinct:

- **Cancellation** is a user decision. It propagates a `cancel` frame to the device,
  terminates in-flight work, and lands the task in `CANCELLED`.
- **Timeout** is a deadline being exceeded. It records a failure reason and lands the task
  in `FAILED` (or `NEEDS_INTERVENTION` when manual cleanup may be required).

Conflating them loses the information an operator needs: whether someone stopped this or
whether it ran out of time.

## 8. Progress streaming

`TaskEvent` rows are the source of truth. `/ws/v1/tasks/{task_id}/events` replays from a
client-supplied index and then streams live, so a client that reconnects loses nothing. The
WebSocket is a projection of the durable log, never the only copy.

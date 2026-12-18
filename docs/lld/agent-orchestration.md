# E.D.I.T.H. — Agent Orchestration

> **Ownership:** Phase 6. Designed in Phase 1.

## 1. Shape

A supervisor-based graph built on LangGraph. The supervisor owns routing and budgets;
specialized agents own narrow competencies. There is no free-form agent-to-agent chatter —
delegation flows through the supervisor, which is what keeps recursion bounded and traces
readable.

```mermaid
flowchart TB
  Intent[Intent_understanding]
  Super[Supervisor]
  Plan[Planning]
  RAG[RAG_agent]
  Mem[Memory_agent]
  Comp[Computer_control]
  Code[Coding]
  Term[Terminal]
  FS[Filesystem]
  Git[Git_and_GitHub]
  Ver[Verification]
  Policy[Policy_engine_deterministic]
  Done[Final_response]

  Intent --> Super
  Super --> Plan
  Super --> RAG
  Super --> Mem
  Plan --> Super
  RAG --> Super
  Mem --> Super
  Super --> Comp
  Super --> Code
  Super --> Term
  Super --> FS
  Super --> Git
  Comp --> Policy
  Code --> Policy
  Term --> Policy
  FS --> Policy
  Git --> Policy
  Policy --> Ver
  Ver --> Super
  Super --> Done
```

The policy engine sits on the only path from a proposed action to an executed one. It is
plain deterministic Python with no model calls, which is what makes "the LLM never
authorizes anything" a structural property rather than a guideline.

## 2. Agents

| Agent | Responsibility |
| --- | --- |
| Supervisor | Routing, delegation, budget enforcement, error handling, final response |
| Intent understanding | Classify the goal; identify the target device, project and scope |
| Planning | Produce an ordered, typed execution plan with success criteria per step |
| Computer control | Translate a plan step into a concrete device command |
| Coding | Read and modify source; propose diffs |
| Terminal | Construct and interpret command executions |
| Filesystem | Locate, read and write files within authorized scopes |
| Git / GitHub | Status, diff, commit, branch, push, pull request |
| RAG | Retrieve grounding context from the knowledge engine |
| Memory | Retrieve and write durable user and project memories |
| Verification | Check actual outcomes against the step's declared success criteria |

Verification is a first-class agent rather than a final prose summary. "The server started"
must mean a port responded, not that a process was spawned without an immediate error.

## 3. State and checkpointing

Graph state carries: the instruction, resolved tenant/user/device context, retrieved
context, the plan, completed step results, accumulated cost and token usage, and the
remaining budget.

Checkpoints are persisted (`agent_checkpoints`) so a run survives a worker restart and can
resume rather than replay side effects. Durable conversation history is stored separately
from these checkpoints: the conversation is a user-facing record, the checkpoint is machine
state that can be pruned.

## 4. Budgets and loop control

- Maximum graph steps per run.
- Maximum delegation depth; the supervisor refuses to re-enter an agent beyond it.
- Maximum token spend and maximum cost per task.
- Wall-clock deadline inherited from the task.
- A repetition detector that halts when the same tool is proposed with the same arguments
  after the same failure.

Any limit being hit ends the run with a recorded reason. Unbounded agent loops are the
default failure mode of this architecture, so the bounds are enforced in code rather than
requested in a prompt.

## 5. Human in the loop

LangGraph interrupts implement approval gates. When the policy engine marks a step as
requiring approval, the graph interrupts, the task moves to `AWAITING_APPROVAL`, and the
run resumes from the checkpoint once a decision is recorded. A rejection is a normal
outcome, not an error.

## 6. Tool calling

Agents call tools from the central registry. Each registry entry declares its name,
description, input and output schemas, required permissions, risk level, timeout, tenant
and device requirements, idempotency and approval policy. Tool inputs are schema-validated
before execution — never passed through as free-form strings.

## 7. Model routing

The router selects a model per node based on task complexity, required context window,
tool-calling support, multimodal needs, latency sensitivity, cost and current provider
availability. Model names are never hardcoded in agent code; they come from validated
configuration and database records, so a provider outage or a price change is a
configuration edit rather than a deployment.

## 8. Observability

Each run emits a trace with the correlation ID of the originating request: node
transitions, routing decisions, tool calls with redacted arguments, token usage and cost.
Agent evaluation metrics (task completion, tool selection accuracy, recovery rate,
unauthorized action rate, human intervention rate, latency, cost per task) are computed
from these traces in Phase 8.

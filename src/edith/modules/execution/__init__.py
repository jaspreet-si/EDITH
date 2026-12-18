"""Execution: the task state machine.

**Phase 4.** Not yet implemented.

Owns: ``tasks``, ``task_steps``, ``task_events``, ``task_results``, ``execution_logs``, and
the transitions between CREATED, UNDERSTANDING, PLANNING, AWAITING_APPROVAL, QUEUED,
EXECUTING, VERIFYING, RETRYING, COMPLETED, FAILED, CANCELLED and NEEDS_INTERVENTION.

Boundary: an illegal transition raises rather than silently correcting itself. A task that
quietly skips AWAITING_APPROVAL is a security incident, not a glitch.
See ``docs/lld/task-execution.md``.
"""

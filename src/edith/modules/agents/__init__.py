"""Agents: the supervisor graph and its specialists.

**Phase 6.** Not yet implemented.

Owns: ``agent_definitions``, ``agent_runs``, ``agent_steps``, ``agent_checkpoints``, the
LangGraph supervisor, and the intent, planning, computer control, coding, terminal,
filesystem, git, RAG, memory and verification agents.

Boundary: agents *propose*. They never authorize. Every proposed action crosses the
deterministic policy engine in :mod:`edith.modules.security` before it has any effect.
Step, depth, cost and time budgets are enforced in code, not requested in a prompt.
See ``docs/lld/agent-orchestration.md``.
"""

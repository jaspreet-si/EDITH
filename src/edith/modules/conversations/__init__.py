"""Conversations: durable chat history.

**Phase 7.** Not yet implemented.

Owns: ``conversations``, ``messages``, ``conversation_summaries``.

Boundary: user-facing conversation history only. Agent execution checkpoints are machine
state owned by :mod:`edith.modules.agents` and are kept separate, because the two have
different lifetimes and different pruning rules.
"""

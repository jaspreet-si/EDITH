"""Memory: durable user and project knowledge.

**Phase 7.** Not yet implemented.

Owns: ``user_memories``, ``project_memories``, ``conversation_memory``, and the retrieval
that surfaces them.

Boundary: memories are tenant-scoped facts, not a cache of conversation text. Writing a
memory is an explicit decision with provenance, so a stale or wrong memory can be traced
back to the turn that created it.
"""

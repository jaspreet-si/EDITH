"""Context management: token-aware assembly of model input.

**Phase 7.** Not yet implemented.

Owns: assembling system instructions, recent turns, summaries, memories, retrieval
results, active task context, tool definitions and agent state into a single prompt that
fits the target model's window; plus sliding windows, summarization and compaction.

Boundary: this module decides what the model sees. It never sends the full history
blindly, and it never includes credentials.
"""

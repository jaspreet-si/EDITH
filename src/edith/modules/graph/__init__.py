"""Graph: the knowledge graph layer.

**Phase 8.** Not yet implemented.

Owns: ``entities``, ``relationships``, ``graph_sources``, entity and relationship
extraction, entity resolution, and relationship-aware retrieval over Neo4j.

Boundary: the graph is a derived store. It must be fully rebuildable from PostgreSQL and
object storage, so it never becomes authoritative for any fact.
"""

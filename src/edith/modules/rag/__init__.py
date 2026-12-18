"""RAG: ingestion, chunking, retrieval and routing.

**Phase 8.** Not yet implemented.

Owns: ``documents``, ``document_versions``, ``document_chunks``, ``ingestion_jobs``,
parent-child chunking, dense and BM25 retrieval, Reciprocal Rank Fusion, reranking, and
the retrieval router.

Boundary: permission filters are applied inside the retrieval query, never as a post-filter
on results — post-filtering returns degraded results and reveals that something was
withheld. Retrieval is routed rather than uniform; not every technique runs for every
query. See ``docs/lld/rag-architecture.md``.
"""

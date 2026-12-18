# E.D.I.T.H. — RAG Architecture

> **Ownership:** Phase 8. Designed in Phase 1.

## 1. Principle

Retrieval is routed, not uniform. Running dense search, BM25, graph traversal and reranking
for every query wastes latency and money on questions that needed one lookup. A classifier
picks a strategy per query, and the chosen strategy is recorded so retrieval quality can be
attributed later.

## 2. Ingestion

```mermaid
flowchart LR
  C[Client] -->|request_upload_url| API
  API -->|presigned_url| C
  C -->|PUT_bytes| S3[(Object_storage)]
  S3 -->|storage_event| MQ[RabbitMQ]
  MQ --> V[validate]
  V --> Scan[malware_scan]
  Scan --> Ext[extract]
  Ext --> OCR[ocr_and_transcription]
  OCR --> Chunk[parent_child_chunking]
  Chunk --> Emb[embeddings]
  Emb --> Milvus[(Milvus)]
  Chunk --> Ent[entity_extraction]
  Ent --> Neo[(Neo4j)]
  Chunk --> PG[(PostgreSQL_metadata)]
```

Bytes never pass through the API process. Each stage records status on the `ingestion_jobs`
row so a failure is resumable from the stage that failed rather than from the beginning.
Documents are versioned; re-ingesting a changed file creates a new version and retires the
old chunks rather than mutating them in place.

## 3. Chunking

Parent-child: parents are coherent document sections, children are retrieval-sized spans.
Search runs over children for precision; the parent is reconstructed for the model so it
sees enough surrounding context to answer. The parent-child relationship is stored in
PostgreSQL, which is why the vector store never needs to be authoritative.

## 4. Retrieval strategies

| Strategy | When the router picks it |
| --- | --- |
| Dense vector | Semantic or paraphrased questions |
| BM25 sparse | Exact identifiers, error strings, symbol names, rare tokens |
| Hybrid + RRF | Mixed intent, or when either path alone is low confidence |
| GraphRAG | Relationship questions ("what depends on this service") |
| Metadata-filtered | A known project, document or time range narrows the space first |

Reciprocal Rank Fusion merges ranked lists without needing comparable scores across
retrievers. A cross-encoder reranker refines the top candidates afterwards.

BM25 matters more here than in a typical document system: this corpus contains source code,
and a developer searching for an exact function name is badly served by embeddings alone.

## 5. Agentic retrieval

Query classification, rewriting, expansion and decomposition run before retrieval;
retrieval quality assessment runs after. A low-quality result triggers one bounded
re-retrieval with a different strategy rather than an open-ended loop.

Generation is grounded: answers cite the chunks they used, and a claim without retrieved
support is reported as unsupported rather than asserted.

## 6. Multimodal

PDF, DOCX, TXT, Markdown, CSV, Excel, images, audio, video and source code, each with a
modality-appropriate parser — OCR for scanned images, transcription for audio and video,
structure-aware parsing for code and tabular data. Parsers run in workers with resource
bounds, since a malicious or malformed file must not take down an API process.

## 7. Access control

Permission filters are applied **inside** the retrieval query, not as a post-filter on
results. Post-filtering leaks: a top-k search that silently drops unauthorized hits returns
fewer, worse results and tells an attacker that something was there. Tenant and
document-level permissions are part of every vector, sparse and graph query.

## 8. Evaluation

Retrieval: Precision@K, Recall@K, Hit Rate, MRR, NDCG.
Generation: faithfulness, answer relevancy, answer correctness, context precision, context
recall, hallucination detection.

Golden datasets are versioned with the code. Any change to prompts, models, chunking or
retrieval configuration runs the regression suite before it ships. LLM-based judges measure
quality only; security properties are asserted deterministically.

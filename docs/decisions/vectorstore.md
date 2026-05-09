# Vectorstore — Decision Log

**Date:** 2026-05-09  
**Phase:** Ingestion 1.5 — Storage layer  
**Decision:** ChromaDB — single collection, cosine distance, upsert by deterministic ID

---

## Context

Persistence layer for 384-dim normalized vectors produced by `E5Embedder`.  
Current scale: ~1705 chunks across 4 PDFs (Nachi 34, Siemens 1495, MindVision 168, OPC UA 8).

Required operations:
- Upsert chunks (idempotent re-indexing)
- Delete all chunks for one source (partial re-index when a manual is updated)
- Top-k cosine similarity retrieval
- Metadata filtering by source document

## Why no eval script

Unlike extraction, chunking, and embeddings, there is no quality metric to benchmark here — it is a persistence layer. The question is not "which store retrieves better?" (all use the same vectors) but "which API fits the operations we need?" That is a design judgment, not an empirical measurement.

## Candidates considered

| Store | Delete by source | Metadata filter | Local persistence | Complexity |
|---|---|---|---|---|
| **ChromaDB** | Yes (`where` clause) | Yes | Embedded, disk-native | Low |
| LanceDB | Yes (predicate) | Yes (columnar) | Disk-native | Medium |
| FAISS + SQLite | Manual (full rebuild) | Via SQLite | Manual serialization | High |
| SQLite + numpy | `DELETE WHERE source=X` | SQL | Native | Medium |
| Qdrant (local) | Yes (payload filter) | Yes | Disk-native | High |

**FAISS** eliminated immediately: no delete-by-metadata — re-indexing one manual would require rebuilding the entire index.

**SQLite + numpy**: valid at this scale, but requires hand-rolling cosine similarity, schema management, and vector serialization. No benefit over ChromaDB for the added code.

**LanceDB / Qdrant**: more complex APIs with less RAG documentation. Would match ChromaDB's capabilities at the cost of steeper setup.

## Why ChromaDB

- Single dependency, no server, no Docker
- `collection.upsert()` + `collection.delete(where=...)` map directly to the required operations
- `get_or_create_collection` with `hnsw:space: cosine` handles normalized vectors correctly (inner product = cosine on L2-normalized inputs)
- Scales to tens of thousands of chunks without architectural change
- Deterministic IDs (`{source_stem}_chunk_{index}`) make upsert idempotent

## Design decisions

**Single collection** — all PDFs in one `manuals` collection, filtered by `source` metadata when needed. Enables cross-document retrieval without the query layer needing to know which collection to target.

**ID scheme** — `{source_stem}_chunk_{chunk_index}` (e.g., `siemens_plc_s71200_manual_es_chunk_0042`). Stable across re-indexing runs; upsert updates in place without duplicates.

**Versioning via `IndexTracker`** — separate `storage/index.json` stores `{source_id → hash, indexed_at, chunks, model}`. Hash is SHA-256 of `ExtractionResult.full_text` (not the PDF file), so PDF metadata changes do not trigger unnecessary re-indexing. Versioning logic in `scripts/run_pipeline.py`:

```
hash(extracted text) == stored hash  →  skip
source exists but hash differs       →  delete + reindex
source not in tracker               →  index and register
```

## Known limitations

- No multi-tenancy — all users share one collection (not a concern for this project)
- ChromaDB HNSW index is approximate at very large scale; exact brute-force only below ~10k vectors (current scale is well below this)

## Reproducibility

```bash
# Ingest all PDFs from catalog
PYTHONPATH=. uv run python scripts/run_pipeline.py

# Ingest a single PDF
PYTHONPATH=. uv run python scripts/run_pipeline.py --pdf data/manuals/protocols/opcua/opcua_connection_guide_de.pdf

# Ingest + query
PYTHONPATH=. uv run python scripts/run_pipeline.py --query "Welchen Standard-Port verwendet der OPC UA Server?"
```

# Embedding Model — Decision Log

**Date:** 2026-05-09  
**Phase:** Ingestion 1.4 — Embeddings layer  
**Decision:** `intfloat/multilingual-e5-small` via `sentence-transformers`

---

## Context

Manuals are in 3 languages (EN, ES, DE). A multilingual model is required.  
Evaluated on retrieval quality (Hit@K, MRR) using 6 validated Q&A pairs across all 4 PDFs.

## Results

| Model | Dims | Hit@1 | Hit@3 | Hit@5 | MRR | Siemens embed (s) |
|---|---|---|---|---|---|---|
| paraphrase-multilingual-mpnet-base-v2 | 768 | 50% | 83% | 83% | 0.63 | 11.7 |
| **intfloat/multilingual-e5-small** | **384** | **50%** | **100%** | **100%** | **0.75** | **16.4** |
| BAAI/bge-m3 | 1024 | 50% | 100% | 100% | 0.75 | 752.7 |

## Why each was eliminated

**mpnet** — misses `mindvision_q5` at rank 7 (outside top-5). MRR 0.63 vs 0.75. Lower retrieval quality for code-heavy technical content.

**bge-m3** — identical quality to e5-small but 46× slower on Siemens (752s vs 16s for 1495 chunks). Impractical for re-indexing.

## Why e5-small wins

- 100% Hit@3 and Hit@5 across all 6 Q&A pairs
- MRR 0.75 — same as bge-m3
- Smallest footprint: 117 MB, 384-dim vectors (smallest ChromaDB index)
- 46× faster than bge-m3, 40% faster than mpnet to load

## Implementation note

`multilingual-e5-small` requires prefixes:
- Indexed passages: `"passage: {text}"`
- Queries at retrieval time: `"query: {text}"`

Handled in `E5Embedder.embed()` and `E5Embedder.embed_query()` respectively.

## Reproducibility

```bash
PYTHONPATH=. uv run --group eval python scripts/eval_embedders.py
```

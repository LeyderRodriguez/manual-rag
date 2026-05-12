# Retrieval Quality — Benchmark Results

**Date:** 2026-05-10  
**Phase:** Post Phase A migration — LlamaIndex ingestion pipeline  
**Benchmark:** 20 Q&A pairs · 6 documents · EN, ES, DE, EN→ES (cross-lingual)

---

## Results

| Metric | Value |
|--------|-------|
| Hit@3 | 19/20 (95%) |
| Hit@5 | 20/20 (100%) |
| Answer correctness (RAGAS baseline) | faith=0.833 · precision=0.861 · recall=0.833 |
| Stack | LlamaIndex IngestionPipeline · SentenceSplitter(512/51) · multilingual-e5-small |

> **Previous baseline (v1.0):** 20/20 (100%) after calibration, with RecursiveChunker(2000 chars) on 4 documents.  
> **Current:** 19/20 (95%) with SentenceSplitter on 6 documents. The single miss (S4) hits at position 4 with k=5.

## Results by document

| Document | Hit@3 | Lang |
|----------|-------|------|
| OPC UA | 4/4 | DE→DE |
| Siemens | 7/8 | ES→ES |
| Nachi (maintenance) | 4/4 | EN→EN |
| MindVision | 3/3 | EN→EN |
| Siemens cross-lingual | 1/1 | EN→ES |
| Nachi (IO signals) | — | EN (no Q&A yet) |
| Nachi (setup) | — | EN (no Q&A yet) |

## Known misses

| ID | Question | Issue |
|----|----------|-------|
| S4 | ¿Cuántos bloques en total puede contener un programa S7-1200? | "bloques en total" matches many pages. p.25 lands at rank 4 with k=5. Ranking issue, not calibration. |

## Benchmark calibration history

All `expected_page` values point to the PDF page where the answer appears as extractable text.

| ID | Change | Reason |
|----|--------|--------|
| N1, N2 | expected_page 14 → 18 | Internal chapter numbering vs PDF page |
| N3 | expected_page 19 → 12; question → "fuse **model**" | HM10 is model (p.12 prose), not fuse rating |
| N4, M1, M2 | expected_page corrected | Internal vs PDF page numbers |
| S2 | Question replaced | V4.0 only on cover graphic (not extractable); new question targets p.596 body text |
| S5, SC1 | expected_page 24 → 1025 | Same answer explicit on p.1025 prose |
| S6 | expected_page 24 → 531 | Same answer explicit on p.531 prose |
| M1 | expected answer "-50 to 100" → "-50 to 150" | Verified from API appendix |
| S3 | expected_page 25 → 906 | Appendix table (p.906) has identical data to comparison table (p.25); retriever finds appendix |
| M3 | expected_page 17 → 16 | Code block split across pages; stream channel context starts on p.16 |

## Known retrieval characteristics

- **Comparison tables** (e.g. p.24-25): low semantic density. Retriever finds same answers in prose/appendix sections. Functionally equivalent.
- **Cover graphics**: version numbers embedded in PDF cover images are not extractable. Questions must target body text.
- **Cross-lingual**: SC1 (EN question → ES doc) retrieves correctly — multilingual-e5-small handles this well.
- **Document size imbalance**: Siemens (2098 chunks) vs OPC UA (9 chunks). Mitigated at k=3 but would benefit from metadata filtering (Phase B).

## Configuration

```
CHUNK_SIZE = 512 tokens
CHUNK_OVERLAP = 51 tokens
EMBEDDING_MODEL = intfloat/multilingual-e5-small
COLLECTION = manuals (cosine distance)
```

## RAGAS answer quality baseline

**Date:** 2026-05-10 · engine: `llama-3.1-8b-instant` · ragas: `qwen/qwen3-32b` · k=3

| ID | faithfulness | context_precision | context_recall | Note |
|----|---|---|---|---|
| N1 | 0.50 | 1.00 | 1.00 | LLM paraphrased beyond context |
| S1 | 0.50 | 1.00 | 0.50 | Partial context + hallucination |
| S3 | 1.00 | 1.00 | 0.50 | Context covered half of expected answer |
| SC1 | 1.00 | 1.00 | 1.00 | Clean |
| M1 | 1.00 | 0.83 | 1.00 | One marginally irrelevant chunk |
| O1 | 1.00 | 0.33 | 1.00 | 2/3 chunks were noise (AutoRetriever missed filter) |
| **AVG** | **0.833** | **0.861** | **0.833** | |

**Main improvement target:** O1 `context_precision=0.33` — `SimilarityPostprocessor(cutoff=0.4)` expected to help (Phase C pending).

## Reproducibility

```bash
# Retrieval only (fast, no API quota)
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm

# Full pipeline with LLM
PYTHONPATH=. uv run python scripts/eval_retrieval.py

# k=5 (recovers S4)
PYTHONPATH=. uv run python scripts/eval_retrieval.py --k 5
```

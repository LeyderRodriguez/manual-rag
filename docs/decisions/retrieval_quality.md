# Retrieval Quality — Benchmark Results

**Date:** 2026-05-09  
**Phase:** Validation — before main.py  
**Benchmark:** 20 Q&A pairs · 4 documents · EN, ES, DE, EN→ES (cross-lingual)

---

## Results

| Metric | Value |
|--------|-------|
| Hit@3 | 14/20 (70%) |
| Answer correctness (manual review) | 18/20 (90%) |
| Avg LLM latency (k=3) | 4.1s |
| Model | llama-3.3-70b-versatile via Groq |

Answer correctness is higher than Hit@3 because the LLM recovers correct answers from nearby or related chunks even when the exact source page is not retrieved.

## Results by document

| Document | Hit@3 | Answer correctness | Lang |
|----------|-------|--------------------|------|
| OPC UA | 4/4 | 4/4 | DE→DE |
| Siemens | 7/9 | 8/9 | ES→ES |
| Nachi | 3/4 | 3/4 | EN→EN |
| MindVision | 2/3 | 3/3 | EN→EN |
| Siemens cross-lingual | 0/1 | 1/1 | EN→ES |

## Known failures

### Table retrieval (root cause: low semantic density)

Tables extracted as plain text have few descriptive words relative to their data. The embedding does not match natural language questions well.

| ID | Question | Expected | Status |
|----|----------|----------|--------|
| N3 | Fuse rating of F2 on Standard IO board (UM469) | HM10 (p.19) | Retrieval miss — fuse table |
| S5 | Signal modules supported by CPU 1214C | 8 (p.24) | Retrieval miss — CPU comparison table |
| S6 | PROFINET ports on CPU 1215C | 2 (p.24) | Retrieval miss — CPU comparison table |
| SC1 | Signal modules CPU 1214C (EN question, ES doc) | 8 (p.24) | Retrieval miss — same table |

S5, S6, SC1: LLM recovered the correct answer from appendix pages (p.895, p.1025) — correctness unaffected.  
N3: LLM could not recover — the fuse table data does not appear in any retrieved chunk.

### Semantic mismatch

| ID | Question | Expected | Status |
|----|----------|----------|--------|
| S2 | Firmware version documented in this manual | V4.0 (p.3) | Retriever returns firmware update pages (p.825) instead of prologue |

The word "firmware" appears heavily in the update chapter. The prologue page (p.3) mentions V4.0 but is not semantically dominant for this query.

## Benchmark calibration notes

Nachi and MindVision PDFs use internal chapter numbering (e.g., "1-14") that does not match PDF page numbers. Initial expected_page values used internal numbering — corrected to PDF page numbers after first eval run:

- N1, N2: 14 → 18
- N3: 7 → 19
- N4: 1 → 5
- M1: 14 → 106 (content is in the API appendix, not the overview section)
- M2: 7 → 13
- M3: 10 → 16

M1 expected answer also corrected: "-50 to 100" → "-50 to 150" (verified from appendix API reference).

## Future improvements

- **Table-aware chunking** — detect table regions and index rows as individual chunks with column headers as context. This would fix N3, S5, S6, SC1.
- **Metadata filtering** — filter by source document when the user specifies one, reducing noise from the 1495-chunk Siemens index.
- **k=5 for complex queries** — k=5 adds marginal improvement (+1 hit on S2) at the cost of more context tokens per LLM call.

## Reproducibility

```bash
# Retrieval only (fast, no API quota)
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm

# Full pipeline
PYTHONPATH=. uv run python scripts/eval_retrieval.py

# With k=5
PYTHONPATH=. uv run python scripts/eval_retrieval.py --k 5
```

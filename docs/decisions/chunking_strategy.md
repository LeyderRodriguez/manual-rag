# Chunking Strategy — Decision Log

**Date:** 2026-05-09  
**Phase:** Ingestion 1.3 — Chunking layer  
**Decision:** `RecursiveChunker` — paragraph-aware split, 2000 chars max

---

## Context

Input: `ExtractionResult` from `HybridExtractor` (plain text per page).  
PDFs: Nachi 30p, Siemens 1070p, MindVision 147p, OPC UA 9p — mix of procedural text, parameter tables, and Python code examples.

## Evaluated strategies

| Strategy | Description |
|---|---|
| A — Fixed-size | 512 tokens / 50-token overlap, no boundary awareness |
| B — Recursive paragraph | `\n\n` → `\n` split, 500-token target, merge short segments |
| C — Structure-aware | Header detection → section boundaries → size-bounded within sections |

### Results

| Strategy | Nachi chunks | Siemens chunks | Boundary ratio | List fragments | Smoke test (6 Q) |
|---|---|---|---|---|---|
| A | 19 | 1104 | 0–9% | 9–16 | 6/6 found |
| **B** | **35** | **1501** | **86%** | **0–2** | **6/6 found** |
| C | 203 | 10,886 | 27–45% | 0–1 | 4/6 found |

## Why each was eliminated

**A (fixed-size)** — 0% boundary ratio on Nachi, up to 16 procedure/list splits on MindVision. Cuts mid-sentence by design. Baseline only.

**C (structure-aware)** — Header regex too aggressive: treats uppercase lines, page numbers, and table cells as section boundaries → avg chunk of 34 chars on Nachi, 10,886 chunks on Siemens. Loses 2 of 6 smoke test fragments entirely. The design is sound; the header detection is not. **Revisit** when we can validate regex patterns against actual section structure of each manual.

## Why B wins

- 86% boundary ratio — chunks start at paragraph breaks, not mid-sentence
- 0–2 list fragmentation across all docs
- Finds all 6 validated smoke test fragments
- `_merge_short` avoids orphan segments < 50 chars

## Known limitations

- Splits page by page — content that spans a page boundary is not joined
- No section metadata (`section_title`, `section_number` always absent)
- `content_type` (code/text) not detected — defer until query layer clarifies how it would be used in prompts

## Reproducibility

```bash
PYTHONPATH=. uv run python scripts/eval_chunkers.py
```

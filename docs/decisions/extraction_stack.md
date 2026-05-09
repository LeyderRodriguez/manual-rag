# PDF Extraction Stack — Decision Log

**Date:** 2026-05-09  
**Phase:** Ingestion 1.2 — Extraction layer  
**Decision:** `hybrid_a` — pymupdf primary → pdfplumber fallback

---

## Context

RAG system for technical manuals (Nachi CFDs robot, Siemens S7-1200 PLC, MindVision camera, OPC UA guide). PDFs range from 9 to 1070 pages, mix of digital text and image-heavy layouts.

## Evaluated options

| Extractor | Nachi 30p | Siemens 1070p | MindVision 147p | OPC UA 9p |
|---|---|---|---|---|
| pymupdf | 0.15s / 33,977c | 1.00s / 2,038,872c | 0.13s / 242,347c | 0.01s / 5,261c |
| pdfplumber | 2.20s / 32,298c | 74.14s / 1,962,044c | 8.67s / 228,373c | 0.28s / 4,463c |
| pypdf | 0.58s / 33,685c | 19.67s / 2,019,241c | 2.58s / 238,671c | 0.08s / 5,234c |
| pymupdf4llm | 37.50s / 37,024c | 525.49s / 2,118,551c | 89.62s / 253,908c | 5.99s / 5,661c |
| **hybrid_a** (pymupdf→pdfplumber) | **0.14s / 33,969c** | **1.34s / 2,038,872c** | **0.17s / 242,347c** | **0.03s / 5,202c** |
| hybrid_b (pdfplumber→pypdf) | 4.30s / 32,298c | 564s / 1,962,044c | 17.93s / 228,373c | 0.34s / 4,463c |

`c` = characters extracted.

## Why each was eliminated

**pypdf** — worst text quality of the three plain-text extractors. Produces leading whitespace noise, word-break artifacts (`・W\nhen`). Useful only as last-resort fallback.

**pdfplumber** — 74x slower than pymupdf on Siemens. Good layout awareness and table handling, but prohibitive at scale as primary extractor.

**hybrid_b** — opens pdfplumber once per page inside a ThreadPoolExecutor, making it ~564s on Siemens. Architectural flaw; not fixable without changing it to hybrid_a's approach.

**pymupdf4llm** — produces markdown with semantic headers (`## CFDs CONTROLLER INSTRUCTION MANUAL`) which would benefit chunking. Eliminated because:
- Runs Tesseract OCR aggressively on digital PDFs (all 147 MindVision pages despite being pure text) → 89s vs 0.13s
- OCR on image elements produces garbage (`"eee"` from the Nachi logo, `~~a~~` strikethrough artifacts)
- 525x slower than pymupdf on Siemens
- **Revisit at chunking phase**: if pymupdf4llm can be configured without OCR (`force_text=True` or equivalent), the markdown output may be worth it at acceptable speed.

## Why hybrid_a wins

- Speed near-identical to pymupdf alone (~1s on Siemens)
- Highest char extraction (matches pymupdf exactly — pdfplumber fallback only triggers on empty pages)
- 2 fallbacks on Nachi, 1 on OPC UA — all image-only pages that pdfplumber also can't extract (would need OCR)
- Clean contract: text output per page with extractor metadata

## Known limitations

- 3 pages across all manuals are unextractable (pure image/diagram scans): 2 in Nachi CFDs, 1 in OPC UA guide
- These require OCR — not a current blocker for the RAG system

## Reproducibility

```bash
uv run python scripts/eval_extractors.py
```

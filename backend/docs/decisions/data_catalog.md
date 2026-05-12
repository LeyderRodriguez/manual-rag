# Data Catalog — Decision Log

**Date:** 2026-05-09  
**Phase:** Ingestion — Data management  
**Decision:** `data/_metadata/index.json` as the single source of truth for available manuals

---

## Context

The ingestion pipeline needs to know which PDFs exist, where they are, and enough metadata to filter results by manufacturer or language. This catalog is separate from the ingestion state tracker (`storage/index.json`), which records what has already been processed.

## Responsibilities

`data/_metadata/index.json` answers: what documents exist and what they are. Used by `run_ingest.py` to drive ingestion and to populate ChromaDB metadata (manufacturer, equipment_type, language) per chunk.

Adding a manual to the catalog does not index it — running `run_ingest.py` does.

## Current fields

| Field | Purpose |
|-------|---------|
| `id` | PDF stem — becomes `doc_id` in ChromaDB chunk metadata (document identifier) |
| `file` | Filename for display |
| `path` | Relative path from `data/manuals/` — used to locate the PDF |
| `manufacturer` | Enables future filtering by manufacturer (e.g. "show only Siemens docs") |
| `equipment_type` | Enables future filtering by equipment class (robot, plc, camera…) |
| `language` | ISO code — documents the source language for multilingual-aware retrieval |
| `description` | Long-form summary of document content |

## Why no `title` field yet

The current pipeline surfaces citations as `doc_id` + page number (`source` is reserved by PyMuPDFReader for the page). At 6 documents the `doc_id` stem is readable enough. A `title` field becomes necessary when:

1. Citations shown to the technician need a human-readable manual name
2. The number of manuals grows and stems like `nachi_robot_maintenance_cfds_v3_en` become ambiguous

When that work is done, `title` should be added here and stored as chunk metadata at ingestion time — not mapped in application code. That way any new manual just needs a catalog entry, with no code change.

## Scaling

To add a new manual:
1. Place the PDF in `data/manuals/{equipment_type}/{manufacturer}/`
2. Add an entry to `data/_metadata/index.json`
3. Run `scripts/run_ingest.py`

No code changes required.

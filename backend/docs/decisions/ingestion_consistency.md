# Ingestion Consistency — Fix Record

**Date:** 2026-05-12
**Issue:** Phantom catalog entries on ingestion failure
**Status:** Fixed

---

## Problem

`confirm_add()` in `ManualService` mutated persistent state in the wrong order:

```
1. Copy PDF to data/manuals/  ✅
2. Write entry to catalog     ✅ ← committed before ingestion
3. Index into ChromaDB        🔴 ← can fail
```

If step 3 failed (ChromaDB unavailable, disk full, corrupted PDF), steps 1–2 were already committed. This produced a **phantom entry**: a document visible in `GET /documents` and the UI, but with zero chunks in the vector store. Searching for its content would return no results.

### How it was confirmed

Two tests triggered the failure:

1. **ChromaDB replaced with a file**: `storage/chroma/` replaced with a regular file, causing `chromadb.PersistentClient()` to fail. `ingest_single()` raised an exception, but the catalog already had the entry.
2. **Result**: 7 documents listed via API vs 6 actually indexed. Phantom had no chunks. Required manual cleanup of `index.json` and the orphaned PDF.

### Pattern violated

The function was not **idempotent** and did not provide **transactional guarantees**. Mutations to persistent state (filesystem + JSON catalog) should happen only after all failure-prone operations succeed.

---

## Fix

Reordered `confirm_add()` to index **before** committing to the catalog, with rollback:

```
1. Copy PDF to data/manuals/    ✅
2. Index into ChromaDB          ✅ ← moved first
3. Write entry to catalog       ✅ ← only if step 2 succeeded
```

On failure, the PDF copy is rolled back:

```python
try:
    chunk_counts = ingest_single(...)
except Exception:
    target_path.unlink(missing_ok=True)   # rollback PDF copy
    raise

self._catalog.add_entry(entry)            # only on success
```

### What happens when ingestion fails now

| Resource | State | Consequence |
|----------|-------|-------------|
| PDF in `data/manuals/` | Rolled back (`unlink`) | Clean — no orphan files |
| Catalog entry in `index.json` | Not written | Clean — no phantom entry |
| Temp file in `storage/tmp/` | Preserved | User can retry without re-upload |
| Frontend | Error shown | "Start Over — Upload Again" button |

### What does NOT change

- `delete_document()` still deletes the catalog entry **before** `delete_from_store()`. If `delete_from_store()` fails, stale chunks remain in ChromaDB. This is acceptable because:
  - The catalog is already clean (no visual ghost)
  - Stale chunks are harmless (just occupy space)
  - The next `ingest_catalog(reset=False)` cleans them via `UPSERTS_AND_DELETE`
- `ingest_catalog()` (full re-index) is unchanged — it loads everything from the catalog, which is the source of truth.

---

## Files changed

| File | Change |
|------|--------|
| `src/services/manual_service.py` | Moved `add_entry()` after `ingest_single()` + rollback |

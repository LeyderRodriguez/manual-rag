# Ingestion Automation — Implementation Record

**Date:** 2026-05-11
**Phase:** 2 — Semi-automated ingestion with LLM metadata inference
**Status:** T1–T6 implemented, T7–T9 pending

---

## Context

The original flow required a human to:
1. Place PDF in `data/manuals/{type}/{manufacturer}/`
2. Manually write an entry to `data/_metadata/index.json`
3. Run `scripts/run_ingest.py`

The new flow: `uv run python main.py add-manual path/to/pdf` — LLM infers metadata, user confirms, catalog updates automatically.

---

## Architecture (implemented)

```
main.py                          ← UNIFIED entry point with subcommands
  ↓                                    main.py add-manual path/to.pdf
                                       main.py query "question"
                                       main.py ingest [--reset]
  ↓
src/adapters/cli.py              ← dispatcher: query / ingest / add-manual
  ↓                               user interaction (prompts, confirmations)
src/services/
  ├─ rag_service.py              ← query() + ingest() (unchanged)
  └─ manual_service.py           ← extract_metadata() + confirm_add()
       ├─ src/infrastructure/llm/
       │   ├─ client.py          ← Groq client factory (load_dotenv + auth)
       │   └─ inference.py       ← LLM metadata extraction (llama-3.1-8b-instant)
       ├─ src/infrastructure/storage/catalog.py  ← CatalogRepository
       └─ src/infrastructure/ingestion/pipeline.py ← unchanged
```

---

## Design decisions (final)

### 1. Schema: only `title` added to index.json
`model_family` and `doc_category` rejected as YAGNI. `title` added because IDs like `nachi_robot_maintenance_cfds_v3_en` are unreadable in citations.

### 2. LLM inference receives filename + pages 3-5
Pages 3-5 skip the cover page (which often lacks brand names). Filename is a hint to prevent hallucination. Example: Nachi PDF cover says "CFDs CONTROLLER" but filename `nachi_robot_x_en.pdf` tells the LLM the manufacturer.

### 3. Inference model: `llama-3.1-8b-instant`
Configurable via `INFERENCE_MODEL` in `.env` (separate from `GROQ_MODEL` for query synthesis). 8b is sufficient for structured extraction (classification, not reasoning). Faster = user waits less.

### 4. ManualService split into two public methods
`extract_metadata()` returns draft metadata (no side effects). `confirm_add()` copies PDF + writes catalog + runs pipeline (no user I/O). The adapter handles user interaction between them. This keeps the service testable.

### 5. main.py uses subcommands with legacy fallback
`python main.py query "question"`, `ingest`, `add-manual`. Legacy `python main.py "question"` still works by detecting non-subcommand first args and injecting "query".

### 6. `CatalogRepository` replaces 3 scattered JSON reads
Previously: cli.py, rag_service.py, and pipeline.py each read `index.json` independently. Now all go through `CatalogRepository`.

---

## LLM inference test results

Tested against all 6 PDFs + 1 stale file. Generated `index-v2.json` via LLM and compared against human-written `index.json`.

| Field | Correct | Incorrect | Accuracy |
|---|---|---|---|
| **manufacturer** | 7/7 | 0 | **100%** |
| **equipment_type** | 6/7 | 1 (OPC UA) | **86%** |
| **language** | 7/7 | 0 | **100%** |

### Notable case: OPC UA guide
- **Human wrote:** `manufacturer: nachi, equipment_type: robot, language: de`
- **LLM inferred:** `manufacturer: nachi, equipment_type: protocol, language: de`

The LLM's answer is **more correct** — this is an OPC UA communication protocol guide, not a robot manual. The human entry had `equipment_type: "robot"` because it was placed in `protocols/opcua/` directory but tagged incorrectly.

### Titles
LLM generates descriptive but raw titles (`nachi robot cfds setup manual` vs human `Nachi CFDs Controller — Setup Guide`). Functional but less polished. Acceptable for an automated first pass — the user can refine during confirmation.

---

## Bugs found and fixed during code review

| Bug | Found by | Fix |
|---|---|---|
| Wrong relative path in `confirm_add` (double `manuals/` prefix) | Agent review | Changed `.parent` to direct `self._manuals_base` |
| `CatalogRepository` crashes on missing file (first use) | Agent review | Added `path.exists()` check in `_load_catalog` |
| `GROQ_API_KEY` missing raises ugly `KeyError` | Agent review | Added friendly error message with instructions |
| Legacy mode broken (argparse conflict with subparsers) | Agent review | sys.argv detection before argparse |
| Adapter accessing private `_catalog` / `_storage_path` | Agent review | Added public `@property` accessors |
| `_extract_json` fence matching uses first not last ` ``` ` | Agent review | Changed `re.search` to `str.rfind` |
| Missing `load_dotenv()` in client.py | E2E test | Added `load_dotenv()` call |

---

## Files created/modified

### New files

| File | Lines | Purpose |
|---|---|---|
| `src/infrastructure/llm/__init__.py` | 0 | Package init |
| `src/infrastructure/llm/client.py` | 27 | Groq client factory with env loading |
| `src/infrastructure/llm/inference.py` | 132 | PDF text extraction + LLM metadata inference |
| `src/services/manual_service.py` | 101 | Orchestration: extract_metadata + confirm_add |
| `src/infrastructure/storage/catalog.py` | 83 | CatalogRepository (load/save/add_entry/find_by_id) |

### Modified files

| File | Change |
|---|---|
| `main.py` | Converted to subcommands: query, ingest, add-manual with legacy fallback |
| `src/core/models.py` | Added `ManualEntry` and `InferredMetadata` dataclasses |
| `src/services/rag_service.py` | Uses `CatalogRepository` instead of direct path; added `catalog` and `storage_path` properties |
| `src/adapters/cli.py` | Uses `CatalogRepository`; added `run_ingest()` and `run_add_manual()` |
| `.env` | Added `INFERENCE_MODEL=llama-3.1-8b-instant` |
| `data/_metadata/index.json` | Added `title` field to all 6 entries |
| `.claude/CLAUDE.md` | Updated adding-manual section |

### Deprecated (not deleted)

| File | Replacement |
|---|---|
| `scripts/run_ingest.py` | `main.py ingest [--reset]` |
| `scripts/run_query.py` | `main.py query "question"` |

---

## Remaining tasks

### T7 — TOC extraction (3-level fallback)
Not started. Strategy documented above. Three levels: bookmarks → font-size heuristics → regex heading detection.

### T8 — TOC metadata enrichment in pipeline
Depends on T7. Option C: attach `section_path` to chunk metadata without changing chunk boundaries.

### T9 — API adapter
Future. FastAPI endpoints for frontend. Depends on frontend stack decision (React recommended).

---

## Suggested agent review for next session

If a new agent reviews this, it should focus on:

1. **`run_add_manual` in `cli.py`** — is the interactive flow robust? Does it handle EOF, KeyboardInterrupt, empty input correctly? Does the correction loop allow fixing individual fields?

2. **`confirm_add` in `manual_service.py`** — error handling for: disk full, PDF copy failure, catalog write race condition, ChromaDB write failure during ingestion.

3. **Edge cases in `inference.py`** — PDFs with 0 pages, PDFs with image-only pages (no extractable text), PDFs with only 1-2 pages (pages 3-5 don't exist), very long filenames, filenames without manufacturer hints.

4. **ID generation** — `manual_service.py` generates `id = f"{manufacturer}_{equipment_type}_{stem}"`. ID collisions are resolved with a `_1`, `_2` numeric suffix via a `while find_by_id()` loop. File collisions are also resolved the same way. Both are implemented.

5. **Duplicate detection — known edge case** — `confirm_add` checks for duplicates by comparing the computed **destination path** (`equipment_type/manufacturer/filename`) against existing catalog entries. This correctly allows two PDFs with the same filename from different manufacturers (e.g. `robot/nachi/manual.pdf` vs `robot/siemens/manual.pdf`). However, it does **not** detect the case where the same PDF is renamed before being added (e.g. `socket.pdf` vs `comm.pdf` with identical content). The robust solution is SHA256 content hashing — store a `checksum` field in each catalog entry and compare at add time. Deferred because it requires a schema migration and is not a realistic scenario in the current workflow (users add PDFs directly from the manufacturer folder without renaming).

6. **`CatalogRepository.save()`** — writes the full catalog on every `add_entry()`. For a single add this is fine. For batch operations, it's O(n²). Not a problem at current scale but worth noting.

---

## Quality gate

After any change to ingestion pipeline or TOC extraction:
```bash
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm
```

Report Hit@3 regression if any.

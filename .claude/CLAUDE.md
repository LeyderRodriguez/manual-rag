# CLAUDE.md

## Project

RAG system for querying technical manuals (Nachi, Siemens, MindVision).  
Stack: UV · Python 3.12.13 · LlamaIndex · ChromaDB · Groq

## Architecture

Hexagonal / ports-and-adapters:

| Layer          | Dir                   | Imports from                       |
| -------------- | --------------------- | ---------------------------------- |
| Core           | `src/core/`           | nothing in the project             |
| Services       | `src/services/`       | core, infrastructure               |
| Infrastructure | `src/infrastructure/` | core, LlamaIndex, ChromaDB, Groq   |
| Adapters       | `src/adapters/`       | services only (NOT infrastructure) |

## Commands

```bash
uv run python main.py                    # CLI
uv run uvicorn src.adapters.api.main:app --reload  # API (port 8000)
uv run python main.py ingest [--reset]   # re-index PDFs
```

## Code conventions

- Type hints on all public functions
- Dependency injection — pass deps as parameters, no module-level globals
- No hardcoded paths or API keys — use `.env`
- No silent `except` blocks
- Schema Pydantic models in `src/adapters/api/schemas/`, separate from domain models in `src/core/`
- Service wiring in `src/adapters/api/deps.py` via `@lru_cache`

## Gotchas

- `doc_id` is auto-generated from filename: `{manufacturer}_{equipment_type}_{stem}`, NOT from the `title` field
- `source` metadata key is reserved by PyMuPDFReader for page number (int). Use `doc_id` for document identifier
- PDFs uploaded via API go to `storage/tmp/{uuid}/{filename}` and are cleaned on server startup
- `POST /ingest` without `reset` is enough after deletions — UPSERTS_AND_DELETE removes orphaned chunks automatically. Only use `reset: true` to wipe and re-embed everything from scratch.

## When to consult docs

- Prior architecture decisions → `docs/decisions/`
- Before modifying retrieval → `docs/decisions/stack_decisions.md`
- API spec → `docs/decisions/api_adapter.md`

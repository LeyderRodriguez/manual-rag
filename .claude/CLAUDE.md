# manual-rag monorepo

Monorepo with Python RAG backend (LlamaIndex, ChromaDB, Groq) and React frontend (Vite, shadcn/ui, Tailwind v4).

## Commands

```bash
# Backend (from backend/)
cd backend && uv run python main.py                    # CLI
cd backend && uv run uvicorn src.adapters.api.main:app --reload  # API (port 8000)
cd backend && uv run python main.py ingest [--reset]   # re-index PDFs

# Frontend (from frontend/)
cd frontend && npm run dev                             # Frontend (port 5173)
```

## Backend conventions

- Type hints on all public functions
- Dependency injection — pass deps as parameters
- No hardcoded paths or API keys — use `.env`
- Schema Pydantic models in `src/adapters/api/schemas/`
- Service wiring in `src/adapters/api/deps.py` via `@lru_cache`

## Frontend conventions

- React + TypeScript + Vite + shadcn/ui + Tailwind v4 + TanStack Query
- **Feature-Sliced architecture**: `src/features/<name>/use*.ts` (hooks) → `src/pages/` (composition only)
- Server state via TanStack Query — never `useEffect + useState` for fetching
- API client in `src/lib/api.ts` — all types and calls live here, nowhere else
- See `frontend/.claude/CLAUDE.md` for the full architecture rules — the design agent must follow them

## Gotchas

- `doc_id` is auto-generated from filename: `{manufacturer}_{equipment_type}_{stem}`
- `source` metadata key is reserved by PyMuPDFReader for page number (int)
- PDFs uploaded via API go to `storage/tmp/` and are cleaned on startup
- `POST /ingest` without `reset` is enough after deletions

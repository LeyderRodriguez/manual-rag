# CLAUDE.md

## Project

RAG system for querying technical manuals (Nachi, Siemens, MindVision).  
Stack: UV · Python 3.12.13 · LlamaIndex · ChromaDB · Groq (llama-3.3-70b-versatile)

## Where things live

- Stack and architecture decisions → `docs/decisions/`
- Retrieval benchmark results → `docs/decisions/retrieval_quality.md`
- Manual catalog → `data/_metadata/index.json`
- Eval Q&A set → `data/eval/qa_set.json`

## Quality gate

After touching ingestion or chunk config, run and report Hit@3:

```bash
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm
```

Report any regression.

## Adding a manual — future flow

Once Phase 2 (ingestion automation) is implemented, the flow will be:
```
PYTHONPATH=. uv run python scripts/add_manual.py path/to/manual.pdf
```

See `docs/decisions/ingestion_automation.md` for implementation plan.

## Adding a manual — current (manual)

1. Place PDF in `data/manuals/{equipment_type}/{manufacturer}/`
2. Add entry to `data/_metadata/index.json`
3. `PYTHONPATH=. uv run python scripts/run_ingest.py`

No code changes required.

## Code guidelines

- Type hints on all public functions
- Dependency injection — pass deps as parameters, no module-level globals
- No hardcoded paths or API keys — use `.env`
- No silent `except` blocks
- PDFs and `storage/` are local only, never committed
- Eval scripts require `PYTHONPATH=.` prefix

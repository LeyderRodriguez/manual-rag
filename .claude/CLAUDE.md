# CLAUDE.md

## Project

RAG system for querying technical manuals (Nachi, Siemens, MindVision).

## Stack

- **Package manager**: UV (`pyproject.toml`)
- **Python**: 3.12.13 (pinned in `.python-version`)

## Architecture

Two pipelines sharing the vector store as bridge:

- Ingesta:  extraction → chunking → embeddings → vectorstore
- Query:    vectorstore → retrieval → llm → response

Each layer has an abstract contract — swap any component without breaking others.

## Structure (tentative — evolves with development)

- `src/ingestion/` — PDF extraction, chunking, embeddings
- `src/query/` — retrieval and LLM generation
- `src/storage/` — ChromaDB vector store
- `src/core/` — abstract contracts shared across layers
- `scripts/` — utilities and index generation
- `main.py` — CLI entrypoint
- `data/_metadata/index.json` — catalog of available manuals (id, path, manufacturer, equipment_type, language, description). Drives ingestion — add an entry here before running `run_ingest.py` for a new PDF.
- `storage/index.json` — ingestion state tracker (hash, indexed_at, chunks, model). Managed automatically by `IndexTracker` — do not edit manually.

## Stack decisions

- **PDF extraction**: `hybrid_a` — pymupdf primary, pdfplumber fallback on empty pages. See `scripts/eval_extractors.py` for full benchmark. Revisit `pymupdf4llm` (markdown output) when implementing the chunker.
- **Chunking**: `RecursiveChunker` — paragraph-aware split (\\n\\n → \\n), 2000 chars max, merges short segments. See `scripts/eval_chunkers.py`. Revisit structure-aware (Strategy C) when header detection is improved.
- **Embeddings**: `E5Embedder` — `intfloat/multilingual-e5-small`, 384 dims, requires "passage: "/"query: " prefixes. See `scripts/eval_embedders.py`.
- **Vectorstore**: `ChromaStore` — ChromaDB persistent, single `manuals` collection, cosine distance, upsert by deterministic ID (`{source_stem}_chunk_{index}`). `IndexTracker` manages per-document hash + state in `storage/index.json`. See `docs/decisions/vectorstore.md`.
- **LLM**: `GroqLLM` — `llama-3.3-70b-versatile` via Groq API. Responds in the question's language. Model is a constant in `src/query/llm.py` (not an env var). See `docs/decisions/llm_model.md`. Use `llama-3.1-8b-instant` via `--model` flag or `GroqLLM(model=...)` when hitting rate limits during development.
- **`scripts/` naming**: `eval_` benchmarks · `gen_` artifact generators · `run_` pipeline runners
- **`scripts/benchmarks/`**: one-time research scripts used to select each stack component (`eval_chunkers`, `eval_embedders`, `eval_extractors`, `eval_llm`). Decisions captured in `docs/decisions/`. Unlikely to re-run unless a layer is reconsidered.

## Validation

Pipeline validated end-to-end against a 20-question benchmark (4 docs, EN/ES/DE + cross-lingual). See `scripts/eval_retrieval.py` and `docs/decisions/retrieval_quality.md`.

- **Hit@3**: 14/20 (70%) — text retrieval works well; tables are a known gap
- **Answer correctness**: 18/20 (90%) — LLM recovers some misses from adjacent chunks
- **Known limitation**: table content (fuse lists, CPU comparison tables) has low semantic density; retriever does not rank table chunks well for natural language questions. Tracked in `docs/decisions/retrieval_quality.md`.

## Guidelines

- Code in English
- Type hints on all public functions
- Dependency injection — pass dependencies as parameters, no hardcoding
- Explicit errors — never silent except blocks
- No hardcoded paths or API keys — use .env
- PDFs and storage/ are local only, never committed
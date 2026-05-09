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

## Stack decisions

- **PDF extraction**: `hybrid_a` — pymupdf primary, pdfplumber fallback on empty pages. See `scripts/eval_extractors.py` for full benchmark. Revisit `pymupdf4llm` (markdown output) when implementing the chunker.
- **Chunking**: `RecursiveChunker` — paragraph-aware split (\\n\\n → \\n), 2000 chars max, merges short segments. See `scripts/eval_chunkers.py`. Revisit structure-aware (Strategy C) when header detection is improved.
- **Embeddings**: `E5Embedder` — `intfloat/multilingual-e5-small`, 384 dims, requires "passage: "/"query: " prefixes. See `scripts/eval_embedders.py`.
- **Vectorstore**: `ChromaStore` — ChromaDB persistent, single `manuals` collection, cosine distance, upsert by deterministic ID (`{source_stem}_chunk_{index}`). `IndexTracker` manages per-document hash + state in `storage/index.json`. See `docs/decisions/vectorstore.md`.
- **LLM**: `GroqLLM` — `llama-3.3-70b-versatile` via Groq API. Responds in the question's language. Swap model via `GROQ_MODEL` env var. See `docs/decisions/llm_model.md`.
- **`scripts/` naming**: `eval_` benchmarks · `gen_` artifact generators · `run_` pipeline runners

## Guidelines

- Code in English
- Type hints on all public functions
- Dependency injection — pass dependencies as parameters, no hardcoding
- Explicit errors — never silent except blocks
- No hardcoded paths or API keys — use .env
- PDFs and storage/ are local only, never committed
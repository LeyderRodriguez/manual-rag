# manual-rag

RAG system for querying technical manuals in English, Spanish, and German.

## Documents indexed

| Document | Language | Domain |
|----------|----------|--------|
| Nachi Robot Maintenance (CFDS v3) | EN | Industrial robot maintenance |
| Siemens S7-1200 Manual de sistema | ES | PLC programming |
| MindVision Camera Python Interface | EN | Machine vision SDK |
| OPC UA Connection Guide (Nachi) | DE | Industrial connectivity |

## Stack

| Layer | Component | Decision |
|-------|-----------|----------|
| PDF extraction | `hybrid_a` — pymupdf + pdfplumber fallback | [docs/decisions/extraction_stack.md](docs/decisions/extraction_stack.md) |
| Chunking | `RecursiveChunker` — paragraph-aware, 2000 chars max | [docs/decisions/chunking_strategy.md](docs/decisions/chunking_strategy.md) |
| Embeddings | `intfloat/multilingual-e5-small` (384 dims) | [docs/decisions/embedding_model.md](docs/decisions/embedding_model.md) |
| Vector store | ChromaDB persistent, cosine distance | [docs/decisions/vectorstore.md](docs/decisions/vectorstore.md) |
| LLM | `llama-3.3-70b-versatile` via Groq API | [docs/decisions/llm_model.md](docs/decisions/llm_model.md) |

## Architecture

Two pipelines sharing ChromaDB as the bridge:

```
Ingestion:  PDF → extraction → chunking → embeddings → ChromaDB
Query:      question → embeddings → ChromaDB → retrieval → LLM → answer
```

Each layer implements an abstract contract (`src/core/base.py`), making components swappable without breaking others. The CLI and any future API (FastAPI) are driving adapters — they call the same `src/query/` and `src/ingestion/` core without modification.

```
src/
├── core/          ← abstract contracts (ports)
├── ingestion/     ← PDF extraction, chunking, embeddings
├── query/         ← retrieval and LLM generation
├── storage/       ← ChromaDB vector store
└── cli.py         ← interactive CLI adapter
```

## Setup

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Set GROQ_API_KEY (required) and HF_TOKEN (optional) in .env

# Ingest documents
PYTHONPATH=. uv run python scripts/run_ingest.py
```

### Adding or updating manuals

**New manual:**
1. Place the PDF in `data/manuals/{equipment_type}/{manufacturer}/`
2. Add an entry to `data/_metadata/index.json` (id, path, manufacturer, equipment_type, language, description)
3. Run `scripts/run_ingest.py` — it detects the new entry and indexes it

**Updated manual (new version of an existing PDF):**
1. Replace the PDF at the same path
2. Run `scripts/run_ingest.py` — it detects the content hash changed, deletes the old chunks, and re-indexes

No manual cleanup of ChromaDB or `storage/index.json` needed in either case.

## Usage

### Interactive query loop

```bash
PYTHONPATH=. uv run python main.py
```

```
============================================================
  Manual RAG — Technical Manuals Query System
  Documents: Nachi · Siemens S7-1200 · MindVision · OPC UA
  Type your question, or 'exit' / Ctrl+C to quit.
  Retrieving top-3 chunks per query.
============================================================

Question: What is the OPC UA default port?
→ The standard port is 16664. [opcua_connection_guide_de, p.8]

Question: ¿Cuántos módulos SM soporta la CPU 1214C?
→ La CPU 1214C soporta 8 módulos de señales (SM). [siemens_plc_s71200_manual_es, p.24]

Question: exit
Bye.
```

### Options

```bash
PYTHONPATH=. uv run python main.py --k 5                             # retrieve 5 chunks
PYTHONPATH=. uv run python main.py --show-chunks                     # show retrieved chunks before answer
PYTHONPATH=. uv run python main.py --model llama-3.1-8b-instant      # lighter model (higher rate limits)
```

### Single query (dev/scripting)

```bash
PYTHONPATH=. uv run python scripts/run_query.py "your question"
PYTHONPATH=. uv run python scripts/run_query.py "your question" --k 5 --show-chunks
```

## Validation

Evaluated against a 20-question benchmark covering all 4 documents and 3 languages.

| Metric | Value |
|--------|-------|
| Hit@3 (retrieval) | 14/20 (70%) |
| Answer correctness (manual review) | 18/20 (90%) |
| Avg LLM latency | 4.1s |

Known limitation: table content (fuse lists, CPU comparison tables) ranks poorly in retrieval due to low semantic density. See [docs/decisions/retrieval_quality.md](docs/decisions/retrieval_quality.md).

## Development scripts

```bash
# Re-ingest after adding new PDFs
PYTHONPATH=. uv run python scripts/run_ingest.py

# Run retrieval benchmark (no API quota used)
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm

# Run full pipeline benchmark
PYTHONPATH=. uv run python scripts/eval_retrieval.py

# Single query with chunk inspection
PYTHONPATH=. uv run python scripts/run_query.py "question" --show-chunks
```

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | Yes | Groq API key |
| `STORAGE_PATH` | No | ChromaDB path (default: `storage/`) |
| `HF_TOKEN` | No | HuggingFace token for embedding model download |

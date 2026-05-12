# manual-rag

RAG system for querying technical manuals in English, Spanish, and German.

## Project structure

```
manual-rag/
├── backend/             # Python RAG backend
│   ├── src/             # Hexagonal architecture
│   │   ├── core/        # Domain models
│   │   ├── services/    # Application services
│   │   ├── infrastructure/  # LlamaIndex, ChromaDB, Groq
│   │   └── adapters/    # CLI + FastAPI API
│   ├── main.py          # CLI entrypoint
│   ├── pyproject.toml   # Python dependencies
│   └── scripts/         # Eval & utility scripts
├── frontend/            # React + Vite web UI
│   ├── src/
│   │   ├── pages/       # Route pages
│   │   ├── components/  # React components
│   │   └── lib/         # API client, utils
│   └── package.json
└── README.md
```

## Documents indexed

| Document | Language | Domain |
|----------|----------|--------|
| Nachi Robot Maintenance (CFDs v3) | EN | Industrial robot maintenance |
| Nachi Robot CFDs IO Signals | EN | I/O signal reference |
| Nachi Robot CFDs Setup | EN | Controller setup |
| Nachi OPC UA Connection Guide | DE | Industrial connectivity |
| Siemens S7-1200 System Manual | ES | PLC programming |
| MindVision Camera Python Interface | EN | Machine vision SDK |

## Stack

| Layer | Component |
|-------|-----------|
| PDF extraction | `PyMuPDFReader` (LlamaIndex) |
| Chunking | `SentenceSplitter` — 512 tokens, 51 overlap |
| Embeddings | `intfloat/multilingual-e5-small` (384 dims, multilingual) |
| Vector store | ChromaDB persistent, cosine distance |
| Retrieval | `RetrieverQueryEngine` — flat vector search, optional manufacturer filter |
| Synthesis LLM | `GROQ_MODEL` — generates the final answer |
| Prompts | STRICT (default) or PERMISSIVE mode |

## Architecture

```
Ingestion:  PDF → PyMuPDFReader → SentenceSplitter → HuggingFaceEmbedding → ChromaDB

Query (todos los documentos):
            question → RetrieverQueryEngine → SimilarityPostprocessor → LLM → answer + citations

Query (manufacturer pre-seleccionado):
            question → RetrieverQueryEngine [filter: manufacturer=nachi]
                       → SimilarityPostprocessor → LLM → answer + citations
```

```
backend/src/
├── core/models.py                    ← domain types: Answer, Source, IngestResult
├── services/rag_service.py           ← application service (query + ingest, stateless per call)
├── infrastructure/
│   ├── ingestion/pipeline.py         ← PDF → chunks → embeddings → ChromaDB
│   ├── query/engine.py               ← build_full_engine / build_manufacturer_engine factories
│   ├── query/prompts.py              ← loads STRICT / PERMISSIVE from prompts.yaml
│   ├── query/prompts.yaml            ← prompt templates
│   └── storage/store.py              ← ChromaVectorStore + VectorStoreIndex
└── adapters/cli.py                   ← manufacturer selector, interactive REPL, one-shot mode
```

Adding a manual requires no code changes.

## First-time setup

```bash
# 1. Install dependencies (from backend/)
cd backend && uv sync

# 2. Configure environment
cd backend && cp .env.example .env
# Edit .env — set GROQ_API_KEY (required)

# 3. Index all documents
cd backend && uv run python scripts/run_ingest.py
```

Indexing downloads the embedding model on first run (~90 MB). Subsequent runs skip unchanged documents.

## Daily usage

All commands run from the `backend/` directory:

```bash
cd backend

# Interactive query loop — shows manufacturer selector on startup
uv run python main.py

# One-shot query
uv run python main.py "What is the storage temperature limit for CFDs parts?"

# Options
uv run python main.py --k 5                          # retrieve 5 chunks (default: 3)
uv run python main.py --model llama-3.1-8b-instant   # lighter model (higher rate limits)
uv run python main.py --permissive                   # allow LLM to use own knowledge when context is insufficient
uv run python main.py --verbose                      # show internal logs (HTTP, retriever details)
```

### Interactive mode

On startup, the system asks which equipment to query:

```
¿Sobre qué equipo quieres consultar?
  [1] Mindvision   — camera   · 1 manual
  [2] Nachi        — robot    · 4 manuales
  [3] Siemens      — plc      · 1 manual
  [0] Todos los documentos (default)
```

- Selecting a manufacturer scopes retrieval to that manufacturer's documents.
- Selecting 0 (or pressing Enter) searches across all documents.
- Type `/equipo` at any prompt to re-open the selector without restarting.

## Adding a new manual

1. Place the PDF in `backend/data/manuals/{equipment_type}/{manufacturer}/`
2. Add an entry to `backend/data/_metadata/index.json`:
   ```json
   {
     "id": "unique_id",
     "file": "filename.pdf",
     "path": "equipment_type/manufacturer/filename.pdf",
     "manufacturer": "manufacturer_name",
     "equipment_type": "robot|plc|camera",
     "language": "en|es|de",
     "description": "One-sentence description of what this manual covers."
   }
   ```
3. Re-index: `cd backend && uv run python scripts/run_ingest.py`

The new document is picked up automatically on the next query. No code changes required.

## Query tips

For ambiguous queries, mention the equipment or manufacturer explicitly:

| Less precise | More precise |
|---|---|
| "What does error code 506 mean?" | "What does error code 506 mean in the Nachi robot?" |
| "How are I/O signals classified?" | "How are I/O signals classified in the CFDs controller?" |

Answers are always returned in the same language as the question, regardless of the manual's language.

## Evaluation

Benchmark: 20 Q&A pairs covering all 6 documents in EN, ES, DE + cross-lingual.

| Metric | Value |
|--------|-------|
| Hit@3 (retrieval) | 17/20 (85%) |
| Hit@5 (retrieval) | 19/20 (95%) |
| Answer quality (RAGAS) | run `eval_answers.py` |

```bash
# Retrieval benchmark (no API quota used)
cd backend && uv run python scripts/eval_retrieval.py --no-llm

# Answer quality (RAGAS — uses API quota, run sparingly)
cd backend && uv run --group eval python scripts/eval_answers.py --smoke   # 1 question
cd backend && uv run --group eval python scripts/eval_answers.py           # full set
```

See [backend/docs/decisions/retrieval_quality.md](backend/docs/decisions/retrieval_quality.md) for benchmark history.

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GROQ_API_KEY` | Yes | — | Groq API key |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Synthesis LLM — generates final answers |
| `STORAGE_PATH` | No | `storage/` | ChromaDB persistence path |

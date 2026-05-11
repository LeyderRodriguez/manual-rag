# manual-rag

RAG system for querying technical manuals in English, Spanish, and German.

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
| Routing | `RouterQueryEngine` — one tool per manufacturer, LLM selects |
| Filter LLM | `GROQ_FILTER_MODEL` — selects which manufacturer tool to query |
| Synthesis LLM | `GROQ_MODEL` — generates the final answer |
| Prompts | STRICT (default) or PERMISSIVE mode |

## Architecture

```
Ingestion:  PDF → PyMuPDFReader → SentenceSplitter → HuggingFaceEmbedding → ChromaDB

Query:      question → RouterQueryEngine (LLMMultiSelector)
                          ├── Tool: Nachi    [filter: manufacturer=nachi]
                          ├── Tool: Siemens  [filter: manufacturer=siemens]
                          └── Tool: MindVision [filter: manufacturer=mindvision]
                       → RetrieverQueryEngine → SimilarityPostprocessor → LLM → answer + citations
```

```
src/
├── core/models.py                    ← domain types: Answer, Source, IngestResult
├── services/rag_service.py           ← application service (query + ingest)
├── infrastructure/
│   ├── ingestion/pipeline.py         ← PDF → chunks → embeddings → ChromaDB
│   ├── query/engine.py               ← RouterQueryEngine factory
│   ├── query/prompts.py              ← STRICT / PERMISSIVE prompt templates
│   └── storage/store.py              ← ChromaVectorStore + VectorStoreIndex
└── adapters/cli.py                   ← interactive REPL and one-shot mode
```

Router tools are generated dynamically from `data/_metadata/index.json` — adding a manual under an existing manufacturer requires no code changes.

## First-time setup

```bash
# 1. Install dependencies
uv sync

# 2. Configure environment
cp .env.example .env
# Edit .env — set GROQ_API_KEY (required)

# 3. Index all documents
PYTHONPATH=. uv run python scripts/run_ingest.py
```

Indexing downloads the embedding model on first run (~90 MB). Subsequent runs skip unchanged documents.

## Daily usage

```bash
# Interactive query loop
uv run python main.py

# One-shot query
uv run python main.py "What is the storage temperature limit for CFDs parts?"

# Options
uv run python main.py --k 5                          # retrieve 5 chunks (default: 3)
uv run python main.py --model llama-3.1-8b-instant   # lighter model (higher rate limits)
uv run python main.py --permissive                   # allow LLM to use own knowledge when context is insufficient
uv run python main.py --verbose                      # show internal logs (HTTP, router decisions)
```

## Adding a new manual

1. Place the PDF in `data/manuals/{equipment_type}/{manufacturer}/`
2. Add an entry to `data/_metadata/index.json`:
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
3. Re-index: `PYTHONPATH=. uv run python scripts/run_ingest.py`
4. Restart the system — the router picks up the new manufacturer automatically.

> If the manufacturer already exists, step 4 is enough. No code changes required.

## Query tips

The router selects the right manufacturer from context. For ambiguous queries, mention the manufacturer explicitly:

| Less precise | More precise |
|---|---|
| "What does error code 506 mean?" | "What does error code 506 mean in the Nachi robot?" |
| "How are I/O signals classified?" | "How are I/O signals classified in the CFDs controller?" |

## Evaluation

Benchmark: 20 Q&A pairs covering all 6 documents in EN, ES, DE + cross-lingual.

| Metric | Value |
|--------|-------|
| Hit@3 (retrieval) | 19/20 (95%) |
| Hit@5 (retrieval) | 20/20 (100%) |
| Answer quality (RAGAS) | run `eval_answers.py` |

```bash
# Retrieval benchmark (no API quota used)
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm

# Answer quality (RAGAS — uses API quota, run sparingly)
PYTHONPATH=. uv run --group eval python scripts/eval_answers.py --smoke   # 1 question
PYTHONPATH=. uv run --group eval python scripts/eval_answers.py           # full set
```

See [docs/decisions/retrieval_quality.md](docs/decisions/retrieval_quality.md) for benchmark history.

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GROQ_API_KEY` | Yes | — | Groq API key |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Synthesis model — generates final answers |
| `GROQ_FILTER_MODEL` | No | `llama-3.3-70b-versatile` | Router model — selects which manufacturer tool to query. Needs reliable output; avoid 8b models. |
| `STORAGE_PATH` | No | `storage/` | ChromaDB persistence path |

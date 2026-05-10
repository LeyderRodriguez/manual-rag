# manual-rag

RAG system for querying technical manuals in English, Spanish, and German.

## Documents indexed

| Document | Language | Domain |
|----------|----------|--------|
| Nachi Robot Maintenance (CFDS v3) | EN | Industrial robot maintenance |
| Nachi Robot CFDS IO Signals | EN | I/O signal reference |
| Nachi Robot CFDS Setup | EN | Controller setup |
| Nachi OPC UA Connection Guide | DE | Industrial connectivity |
| Siemens S7-1200 Manual de sistema | ES | PLC programming |
| MindVision Camera Python Interface | EN | Machine vision SDK |

## Stack

| Layer | Component |
|-------|-----------|
| PDF extraction | `PyMuPDFReader` (LlamaIndex) |
| Chunking | `SentenceSplitter` — 512 tokens, 51 overlap |
| Embeddings | `intfloat/multilingual-e5-small` (384 dims) |
| Vector store | ChromaDB persistent, cosine distance |
| Retrieval | `VectorIndexAutoRetriever` — LLM-inferred metadata filters |
| LLM | `llama-3.3-70b-versatile` via Groq API |
| Prompts | `src/query/prompts.yaml` |

See [docs/decisions/stack_decisions.md](docs/decisions/stack_decisions.md) for full rationale.

## Architecture

Two pipelines sharing ChromaDB as the bridge:

```
Ingestion:  PDF → PyMuPDFReader → SentenceSplitter → HuggingFaceEmbedding → ChromaDB
Query:      question → VectorIndexAutoRetriever → LLM (STRICT/PERMISSIVE) → answer + citations
```

```
src/
├── ingestion/pipeline.py   ← PDF → chunks → embeddings → ChromaDB
├── query/engine.py         ← VectorIndexAutoRetriever + RetrieverQueryEngine
├── query/prompts.yaml      ← prompt templates (strict / permissive)
├── storage/store.py        ← ChromaVectorStore + VectorStoreIndex factory
└── cli.py                  ← interactive REPL
```

## Setup

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Set GROQ_API_KEY (required) and HF_TOKEN (optional, for embedding model download)

# Ingest documents
PYTHONPATH=. uv run python scripts/run_ingest.py
```

### Adding a new manual

1. Place the PDF in `data/manuals/{equipment_type}/{manufacturer}/`
2. Add an entry to `data/_metadata/index.json` (id, path, manufacturer, equipment_type, language, description)
3. Run `scripts/run_ingest.py` — indexes the new entry automatically

## Usage

### Interactive query loop

```bash
PYTHONPATH=. uv run python main.py
PYTHONPATH=. uv run python main.py --k 5                         # retrieve 5 chunks
PYTHONPATH=. uv run python main.py --show-chunks                 # show retrieved chunks before answer
PYTHONPATH=. uv run python main.py --permissive                  # allow LLM to supplement with own knowledge
PYTHONPATH=. uv run python main.py --model llama-3.1-8b-instant  # lighter model (higher rate limits)
```

### Single query

```bash
PYTHONPATH=. uv run python scripts/run_query.py "your question"
PYTHONPATH=. uv run python scripts/run_query.py "your question" --k 5 --show-chunks
```

## Evaluation

Benchmark: 20 Q&A pairs covering all 6 documents in EN, ES, DE + cross-lingual.

| Metric | Value |
|--------|-------|
| Hit@3 (retrieval) | 18-19/20 — S4 consistent miss at k=3, hits at k=5 |
| Hit@5 (retrieval) | 20/20 (100%) |
| Answer quality (RAGAS) | run `eval_answers.py` |

```bash
# Retrieval benchmark (no API quota used)
PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm

# Full retrieval benchmark
PYTHONPATH=. uv run python scripts/eval_retrieval.py

# Answer quality (RAGAS — uses API quota)
PYTHONPATH=. uv run --group eval python scripts/eval_answers.py
```

See [docs/decisions/retrieval_quality.md](docs/decisions/retrieval_quality.md) for full benchmark history.

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | Yes | Groq API key |
| `GROQ_MODEL` | No | Override default model (default: `llama-3.3-70b-versatile`) |
| `STORAGE_PATH` | No | ChromaDB path (default: `storage/`) |
| `HF_TOKEN` | No | HuggingFace token for embedding model download |

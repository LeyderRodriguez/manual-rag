# Architecture — Ports & Adapters (Hexagonal)

## Why this pattern

The system needs to work today as a CLI and tomorrow as a web/app frontend without rewriting the core logic. Ports & Adapters (also called Hexagonal Architecture) makes that possible by enforcing a strict rule: **the domain never imports from the outside world**.

### How it differs from other patterns

| Pattern | Organizes by | Swap a framework? |
|---------|-------------|-------------------|
| MVC / classic layers | Technical role (controller, model, view) | Touches every layer |
| Ports & Adapters | Direction of dependency | Only swap the adapter |
| Microservices | Deployment unit / process boundary | Different axis entirely |

Microservices are orthogonal to this — you could split this system into an ingestion service and a query service in the future, each internally hexagonal.

## Layer map

```
┌──────────────────────────────────────────────┐
│  Adapters  src/adapters/                      │
│  CLI today · FastAPI tomorrow · anything else │
│  Only imports from src/services/              │
├──────────────────────────────────────────────┤
│  Services  src/services/                      │
│  RAGService — orchestrates use cases          │
│  Returns core types (Answer, Source)          │
│  Only imports from src/core/ + src/infra/     │
├──────────────────────────────────────────────┤
│  Core  src/core/                              │
│  Answer, Source, IngestResult                 │
│  Pure Python dataclasses — zero framework     │
│  deps. Never changes when infra changes.      │
├──────────────────────────────────────────────┤
│  Infrastructure  src/infrastructure/          │
│  ingestion/   LlamaIndex IngestionPipeline    │
│  query/       LlamaIndex QueryEngine          │
│  storage/     ChromaDB + VectorStoreIndex     │
│  Imports LlamaIndex, chromadb, HuggingFace    │
└──────────────────────────────────────────────┘
```

## Dependency rule

```
adapters → services → core
                  ↘ infrastructure → core
```

Infrastructure imports from core (to return core types).  
Services import from both core and infrastructure.  
Adapters import only from services.  
**Core imports nothing from this project.**

## What this buys us

**Adding a web frontend:**  
Create `src/adapters/api.py` (FastAPI). Import `RAGService`. Done.  
Zero changes to services, core, or infrastructure.

**Swapping the LLM provider (Groq → OpenAI):**  
Change `src/infrastructure/query/engine.py`.  
`RAGService`, `Answer`, CLI — untouched.

**Swapping the vector store (ChromaDB → Pinecone):**  
Change `src/infrastructure/storage/store.py`.  
Everything else — untouched.

## Entry points

| Command | What it does |
|---------|-------------|
| `uv run python main.py` | Interactive CLI (loop) |
| `uv run python main.py "question"` | One-shot query |
| `uv run python scripts/run_ingest.py` | Index PDFs into ChromaDB |
| `uv run python scripts/eval_retrieval.py --no-llm` | Hit@3 quality gate |
| `uv run --group eval python scripts/eval_answers.py --smoke` | RAGAS smoke test (1 Q) |
| `uv run --group eval python scripts/eval_answers.py` | Full RAGAS eval (6 Q) |

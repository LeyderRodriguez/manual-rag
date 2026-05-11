"""RAGService — application service layer.

Orchestrates ingestion and query use cases. Adapters (CLI, API) import
this module only. They never import from infrastructure or LlamaIndex directly.

This is the boundary that makes swapping infrastructure transparent:
change ChromaDB → Pinecone or Groq → OpenAI inside infrastructure/,
and this service — and every adapter — stays untouched.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

from src.core.models import Answer, IngestResult, Source

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
CATALOG_PATH = Path("data/_metadata/index.json")
MANUALS_BASE = Path("data/manuals")


class RAGService:
    def __init__(
        self,
        storage_path: Path = STORAGE_PATH,
        model: str | None = None,
        k: int = 3,
        permissive: bool = False,
    ) -> None:
        self._storage_path = storage_path
        self._model = model
        self._k = k
        self._permissive = permissive
        self._engine = None

    def _get_engine(self):
        if self._engine is None:
            from src.infrastructure.query.engine import DEFAULT_MODEL, build_router_engine
            from src.infrastructure.storage.store import get_index

            index = get_index(self._storage_path)
            self._engine = build_router_engine(
                index,
                storage_path=self._storage_path,
                k=self._k,
                permissive=self._permissive,
                model=self._model or DEFAULT_MODEL,
            )
        return self._engine

    def query(self, question: str) -> Answer:
        """Query the RAG system. Returns an Answer with text and sources."""
        engine = self._get_engine()
        response = engine.query(question)

        sources = []
        seen: set = set()
        for node in response.source_nodes:
            meta = node.node.metadata
            doc_id = meta.get("doc_id", "?")
            page = str(meta.get("source", "?"))
            key = (doc_id, page)
            if key not in seen:
                seen.add(key)
                sources.append(Source(
                    doc_id=doc_id,
                    page=page,
                    score=node.score or 0.0,
                    text=meta.get("_original_text", node.node.text),
                ))

        return Answer(text=str(response), sources=sources)

    def ingest(self, reset: bool = False) -> IngestResult:
        """Index all PDFs from the catalog into ChromaDB."""
        from src.infrastructure.ingestion.pipeline import ingest_catalog

        chunk_counts = ingest_catalog(
            catalog_path=CATALOG_PATH,
            manuals_base=MANUALS_BASE,
            storage_path=self._storage_path,
            reset=reset,
        )
        return IngestResult(
            document_count=len(chunk_counts),
            chunk_counts=chunk_counts,
        )

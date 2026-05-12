"""RAGService — application service layer.

Orchestrates ingestion and query use cases. Adapters (CLI, API) import
this module only. They never import from infrastructure or LlamaIndex directly.

This is the boundary that makes swapping infrastructure transparent:
change ChromaDB → Pinecone or Groq → OpenAI inside infrastructure/,
and this service — and every adapter — stays untouched.

query() accepts an optional manufacturer parameter. When provided, it uses a
pre-scoped engine (no router LLM call). Each unique manufacturer (or None for
the full router) gets its own cached engine instance.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

from src.core.models import Answer, IngestResult, Source
from src.infrastructure.storage.catalog import CatalogRepository

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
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
        self._engines: dict[str | None, object] = {}
        self._catalog = CatalogRepository()

    @property
    def catalog(self) -> CatalogRepository:
        return self._catalog

    @property
    def storage_path(self) -> Path:
        return self._storage_path

    def _get_engine(self, manufacturer: str | None):
        if manufacturer not in self._engines:
            from src.infrastructure.query.engine import (
                DEFAULT_MODEL,
                build_full_engine,
                build_manufacturer_engine,
            )
            from src.infrastructure.storage.store import get_index

            index = get_index(self._storage_path)
            model = self._model or DEFAULT_MODEL

            if manufacturer:
                self._engines[manufacturer] = build_manufacturer_engine(
                    index,
                    manufacturer=manufacturer,
                    k=self._k,
                    permissive=self._permissive,
                    model=model,
                )
            else:
                self._engines[None] = build_full_engine(
                    index,
                    k=self._k,
                    permissive=self._permissive,
                    model=model,
                )
        return self._engines[manufacturer]

    def query(self, question: str, manufacturer: str | None = None) -> Answer:
        """Query the RAG system.

        manufacturer — when set, scopes retrieval to that manufacturer's docs.
                       When None, searches across all documents.
        """
        engine = self._get_engine(manufacturer)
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

    def list_manufacturers(self) -> list[dict]:
        seen: dict[str, dict] = {}
        for entry in self._catalog.load():
            mfr = entry.manufacturer
            if mfr not in seen:
                seen[mfr] = {"manufacturer": mfr, "equipment_types": set(), "count": 0}
            seen[mfr]["equipment_types"].add(entry.equipment_type)
            seen[mfr]["count"] += 1
        return list(seen.values())

    def ingest(self, reset: bool = False) -> IngestResult:
        """Index all PDFs from the catalog into ChromaDB."""
        from src.infrastructure.ingestion.pipeline import ingest_catalog

        chunk_counts = ingest_catalog(
            catalog_path=self._catalog.path,
            manuals_base=MANUALS_BASE,
            storage_path=self._storage_path,
            reset=reset,
        )
        return IngestResult(
            document_count=len(chunk_counts),
            chunk_counts=chunk_counts,
        )

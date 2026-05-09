import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import chromadb

from src.core.base import BaseVectorStore, Chunk, EmbeddingResult

COLLECTION_NAME = "manuals"


class ChromaStore(BaseVectorStore):
    def __init__(self, storage_path: Path) -> None:
        storage_path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(storage_path / "chroma"))
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add(self, result: EmbeddingResult) -> int:
        source_id = result.source_path.stem
        ids = [
            f"{source_id}_chunk_{ec.chunk.chunk_index}"
            for ec in result.embedded_chunks
        ]
        self._collection.upsert(
            ids=ids,
            embeddings=[ec.vector for ec in result.embedded_chunks],
            documents=[ec.chunk.text for ec in result.embedded_chunks],
            metadatas=[
                {
                    "source": source_id,
                    "page_start": ec.chunk.page_start,
                    "page_end": ec.chunk.page_end,
                    "chunk_index": ec.chunk.chunk_index,
                    "model": result.model_name,
                }
                for ec in result.embedded_chunks
            ],
        )
        return len(ids)

    def query(self, vector: list[float], k: int) -> list[Chunk]:
        results = self._collection.query(
            query_embeddings=[vector],
            n_results=k,
            include=["metadatas", "documents"],
        )
        chunks = []
        for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
            chunks.append(
                Chunk(
                    text=doc,
                    page_start=meta["page_start"],
                    page_end=meta["page_end"],
                    source_path=Path(meta["source"]),
                    chunk_index=meta["chunk_index"],
                )
            )
        return chunks

    def delete(self, source_id: str) -> None:
        self._collection.delete(where={"source": source_id})

    def count(self, source_id: str) -> int:
        result = self._collection.get(where={"source": source_id}, include=[])
        return len(result["ids"])


class IndexTracker:
    """Tracks per-document ingestion state (hash + chunk count) in a JSON file.

    Used to implement skip / reindex / add logic without querying the vectorstore.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._data: dict = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            return json.loads(self._path.read_text())
        return {}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._data, indent=2))

    def is_current(self, source_id: str, text_hash: str) -> bool:
        entry = self._data.get(source_id)
        return entry is not None and entry["hash"] == text_hash

    def exists(self, source_id: str) -> bool:
        return source_id in self._data

    def update(
        self, source_id: str, text_hash: str, chunks: int, model: str
    ) -> None:
        self._data[source_id] = {
            "hash": text_hash,
            "indexed_at": datetime.now(timezone.utc).isoformat(),
            "chunks": chunks,
            "model": model,
        }
        self._save()

    def remove(self, source_id: str) -> None:
        self._data.pop(source_id, None)
        self._save()


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()

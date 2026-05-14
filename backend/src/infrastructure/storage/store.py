"""Qdrant vector store and VectorStoreIndex setup for the query layer."""

from pathlib import Path

from llama_index.core import VectorStoreIndex
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from src.infrastructure.ingestion.pipeline import COLLECTION_NAME, get_embedding_model

_client: QdrantClient | None = None


def _get_client(storage_path: Path) -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(path=str(storage_path / "qdrant"))
    return _client


def get_vector_store(storage_path: Path) -> QdrantVectorStore:
    client = _get_client(storage_path)
    return QdrantVectorStore(client=client, collection_name=COLLECTION_NAME)


def get_index(storage_path: Path) -> VectorStoreIndex:
    vector_store = get_vector_store(storage_path)
    embed_model = get_embedding_model()
    return VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=embed_model,
    )

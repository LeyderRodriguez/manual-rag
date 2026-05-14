"""Qdrant vector store and VectorStoreIndex setup for the query layer."""

import os

from llama_index.core import VectorStoreIndex
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from src.infrastructure.ingestion.pipeline import COLLECTION_NAME, get_embedding_model

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")

_client: QdrantClient | None = None


def _get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=QDRANT_URL)
    return _client


def get_vector_store() -> QdrantVectorStore:
    client = _get_client()
    return QdrantVectorStore(client=client, collection_name=COLLECTION_NAME)


def get_index() -> VectorStoreIndex:
    vector_store = get_vector_store()
    embed_model = get_embedding_model()
    return VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=embed_model,
    )

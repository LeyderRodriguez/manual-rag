"""ChromaDB vector store and VectorStoreIndex setup for the query layer."""

from pathlib import Path

import chromadb
from llama_index.core import VectorStoreIndex
from llama_index.vector_stores.chroma import ChromaVectorStore

from src.infrastructure.ingestion.pipeline import COLLECTION_NAME, get_embedding_model


def get_vector_store(storage_path: Path) -> ChromaVectorStore:
    client = chromadb.PersistentClient(path=str(storage_path / "chroma"))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    return ChromaVectorStore(chroma_collection=collection)


def get_index(storage_path: Path) -> VectorStoreIndex:
    vector_store = get_vector_store(storage_path)
    embed_model = get_embedding_model()
    return VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=embed_model,
    )

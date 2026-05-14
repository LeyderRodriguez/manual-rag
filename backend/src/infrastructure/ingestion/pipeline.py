"""Ingestion pipeline: PDF → chunks → embeddings → Qdrant.

Uses LlamaIndex IngestionPipeline with:
  - PyMuPDFReader        for PDF extraction (page-level documents)
  - SentenceSplitter     for chunking (token-aware, with overlap)
  - HuggingFaceEmbedding for intfloat/multilingual-e5-small embeddings
  - QdrantVectorStore    for persistence (local embedded, cosine similarity)
  - SimpleDocumentStore  for deduplication across runs (skip unchanged docs)

Deduplication: DocstoreStrategy.UPSERTS_AND_DELETE means:
  - Unchanged docs → skipped (no re-embedding)
  - Changed docs   → re-embedded and updated
  - Removed docs   → deleted from Qdrant
"""

import json
import os
from pathlib import Path

from llama_index.core import SimpleDirectoryReader
from llama_index.core.ingestion import DocstoreStrategy, IngestionPipeline
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.storage.docstore import SimpleDocumentStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.readers.file import PyMuPDFReader
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
COLLECTION_NAME = "manuals"
CHUNK_SIZE = 512
CHUNK_OVERLAP = 51

_DOCSTORE_FILENAME = "docstore.json"

_embedding_model: HuggingFaceEmbedding | None = None


def get_embedding_model() -> HuggingFaceEmbedding:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = HuggingFaceEmbedding(
            model_name=EMBEDDING_MODEL,
            query_instruction="query: ",
            text_instruction="passage: ",
            embed_batch_size=64,
        )
    return _embedding_model


def _load_catalog(catalog_path: Path) -> list[dict]:
    return json.loads(catalog_path.read_text())["manuals"]


def _build_pipeline(
    vector_store: QdrantVectorStore,
    docstore: SimpleDocumentStore,
    strategy: DocstoreStrategy = DocstoreStrategy.UPSERTS_AND_DELETE,
) -> IngestionPipeline:
    return IngestionPipeline(
        transformations=[
            SentenceSplitter(
                chunk_size=CHUNK_SIZE,
                chunk_overlap=CHUNK_OVERLAP,
            ),
            get_embedding_model(),
        ],
        vector_store=vector_store,
        docstore=docstore,
        docstore_strategy=strategy,
    )


def _load_pdf(pdf_path: Path, metadata: dict) -> list:
    docs = SimpleDirectoryReader(
        input_files=[str(pdf_path)],
        file_extractor={".pdf": PyMuPDFReader()},
        file_metadata=lambda _: {
            "doc_id": metadata["id"],       # display / attribution
            "source_doc": metadata["id"],   # filter key (doc_id is reserved by LlamaIndex)
            "manufacturer": metadata["manufacturer"],
            "equipment_type": metadata["equipment_type"],
            "language": metadata["language"],
        },
    ).load_data()
    return docs


def ingest_catalog(
    catalog_path: Path,
    manuals_base: Path,
    storage_path: Path,
    reset: bool = False,
) -> dict[str, int]:
    """Ingest all manuals listed in the catalog into Qdrant.

    Skips documents whose content has not changed since the last run.
    Use reset=True to wipe Qdrant and the docstore and re-index from scratch.

    Returns a dict of {source_id: chunk_count} for each indexed document.
    """
    storage_path.mkdir(parents=True, exist_ok=True)
    docstore_path = storage_path / _DOCSTORE_FILENAME

    client = QdrantClient(url=QDRANT_URL)

    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
            print("  [RESET] Qdrant collection deleted.")
        except Exception as e:
            print(f"  [RESET] Warning: could not delete collection: {e}")
        docstore_path.unlink(missing_ok=True)
        print("  [RESET] Docstore cleared.")
    vector_store = QdrantVectorStore(client=client, collection_name=COLLECTION_NAME)

    docstore = (
        SimpleDocumentStore.from_persist_path(str(docstore_path))
        if docstore_path.exists()
        else SimpleDocumentStore()
    )
    pipeline = _build_pipeline(vector_store, docstore)

    catalog = _load_catalog(catalog_path)
    results: dict[str, int] = {}

    # Collect all documents first — pipeline must run once with all docs together
    # so UPSERTS_AND_DELETE correctly removes nodes from stale/renamed docs
    all_docs = []
    for entry in catalog:
        pdf_path = manuals_base / entry["path"]
        if not pdf_path.exists():
            print(f"  [SKIP] {entry['id']} — file not found: {pdf_path}")
            continue
        print(f"  [LOAD] {entry['id']} ({pdf_path.name})")
        docs = _load_pdf(pdf_path, entry)
        all_docs.extend(docs)
        results[entry["id"]] = 0

    if not all_docs:
        docstore.persist(persist_path=str(docstore_path))
        return results

    print(f"\nIndexing {len(results)} documents...")
    nodes = pipeline.run(documents=all_docs, show_progress=False)

    missing_doc_id = 0
    for node in nodes:
        doc_id = node.metadata.get("doc_id", "")
        if doc_id in results:
            results[doc_id] += 1
        else:
            missing_doc_id += 1
    if missing_doc_id:
        print(f"  [WARN] {missing_doc_id} chunks had no doc_id in metadata — not counted")

    for doc_id, count in results.items():
        print(f"  {doc_id}: {count} chunks")

    docstore.persist(persist_path=str(docstore_path))
    return results


def ingest_single(
    pdf_path: Path,
    metadata: dict,
    storage_path: Path,
) -> dict[str, int]:
    """Ingest a single document into Qdrant.

    Unlike ingest_catalog(), this only processes the given document
    and does not re-load or re-embed existing documents.
    Uses DocstoreStrategy.UPSERTS to avoid deleting existing entries.
    """
    storage_path.mkdir(parents=True, exist_ok=True)
    docstore_path = storage_path / _DOCSTORE_FILENAME

    client = QdrantClient(url=QDRANT_URL)
    vector_store = QdrantVectorStore(client=client, collection_name=COLLECTION_NAME)

    docstore = (
        SimpleDocumentStore.from_persist_path(str(docstore_path))
        if docstore_path.exists()
        else SimpleDocumentStore()
    )

    pipeline = _build_pipeline(
        vector_store=vector_store,
        docstore=docstore,
        strategy=DocstoreStrategy.UPSERTS,
    )

    docs = _load_pdf(pdf_path, metadata)
    doc_id = metadata.get("id", "?")
    print(f"  [LOAD] {doc_id} ({pdf_path.name})")

    nodes = pipeline.run(documents=docs, show_progress=False)

    chunk_count = 0
    for node in nodes:
        if node.metadata.get("doc_id", "") == doc_id:
            chunk_count += 1

    print(f"  {doc_id}: {chunk_count} chunks")

    docstore.persist(persist_path=str(docstore_path))
    return {doc_id: chunk_count}


def delete_from_store(
    doc_id: str,
    storage_path: Path,
) -> dict:
    """Delete all chunks for a document from Qdrant by payload filter.

    Returns status dict with deleted_count and remaining_total.

    Also removes the document from the docstore to prevent hash-dedup from
    skipping a future re-add of the same content.
    """
    client = QdrantClient(url=QDRANT_URL)

    _doc_filter = models.Filter(
        must=[models.FieldCondition(
            key="source_doc",
            match=models.MatchValue(value=doc_id),
        )]
    )

    count_result = client.count(
        collection_name=COLLECTION_NAME,
        count_filter=_doc_filter,
        exact=True,
    )
    deleted_count = count_result.count

    if deleted_count > 0:
        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.FilterSelector(filter=_doc_filter),
        )

    remaining_total = client.count(collection_name=COLLECTION_NAME, exact=True).count

    docstore_path = storage_path / _DOCSTORE_FILENAME
    if docstore_path.exists():
        try:
            docstore = SimpleDocumentStore.from_persist_path(str(docstore_path))
            if docstore.delete_document(doc_id):
                docstore.persist(persist_path=str(docstore_path))
        except Exception as e:
            print(f"  [WARN] Failed to clean docstore for {doc_id}: {e}")

    print(f"  [DELETE] {doc_id}: {deleted_count} chunks removed, {remaining_total} remaining")
    return {"deleted": deleted_count, "remaining_total": remaining_total}

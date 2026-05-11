"""Ingestion pipeline: PDF → chunks → embeddings → ChromaDB.

Uses LlamaIndex IngestionPipeline with:
  - PyMuPDFReader        for PDF extraction (page-level documents)
  - SentenceSplitter     for chunking (token-aware, with overlap)
  - HuggingFaceEmbedding for intfloat/multilingual-e5-small embeddings
  - ChromaVectorStore    for persistence
  - SimpleDocumentStore  for deduplication across runs (skip unchanged docs)

Deduplication: DocstoreStrategy.UPSERTS_AND_DELETE means:
  - Unchanged docs → skipped (no re-embedding)
  - Changed docs   → re-embedded and updated
  - Removed docs   → deleted from ChromaDB
"""

import json
from pathlib import Path

import chromadb
import fitz  # PyMuPDF — already installed via llama-index-readers-file
from llama_index.core import SimpleDirectoryReader
from llama_index.core.ingestion import DocstoreStrategy, IngestionPipeline
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.storage.docstore import SimpleDocumentStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.readers.file import PyMuPDFReader
from llama_index.vector_stores.chroma import ChromaVectorStore

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
COLLECTION_NAME = "manuals"
CHUNK_SIZE = 512
CHUNK_OVERLAP = 51

_DOCSTORE_FILENAME = "docstore.json"
_TOC_CACHE_FILENAME = "toc_cache.json"


def _extract_toc(pdf_path: Path) -> list[str]:
    """Extract section titles from PDF bookmarks (levels 1 and 2 only)."""
    try:
        doc = fitz.open(str(pdf_path))
        toc = doc.get_toc()
        titles = [title for level, title, _ in toc if level <= 2]
        return titles[:30]  # cap to keep descriptions manageable
    except Exception:
        return []


def _load_catalog(catalog_path: Path) -> list[dict]:
    return json.loads(catalog_path.read_text())["manuals"]


def _build_pipeline(
    vector_store: ChromaVectorStore,
    docstore: SimpleDocumentStore,
) -> IngestionPipeline:
    return IngestionPipeline(
        transformations=[
            SentenceSplitter(
                chunk_size=CHUNK_SIZE,
                chunk_overlap=CHUNK_OVERLAP,
            ),
            HuggingFaceEmbedding(
                model_name=EMBEDDING_MODEL,
                query_instruction="query: ",
                text_instruction="passage: ",
            ),
        ],
        vector_store=vector_store,
        docstore=docstore,
        docstore_strategy=DocstoreStrategy.UPSERTS_AND_DELETE,
    )


def _load_pdf(pdf_path: Path, metadata: dict) -> list:
    docs = SimpleDirectoryReader(
        input_files=[str(pdf_path)],
        file_extractor={".pdf": PyMuPDFReader()},
        file_metadata=lambda _: {
            "doc_id": metadata["id"],       # display / attribution
            "source_doc": metadata["id"],   # ChromaDB-safe filter key (doc_id is reserved by LlamaIndex)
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
    """Ingest all manuals listed in the catalog into ChromaDB.

    Skips documents whose content has not changed since the last run.
    Use reset=True to wipe ChromaDB and the docstore and re-index from scratch.

    Returns a dict of {source_id: chunk_count} for each indexed document.
    """
    storage_path.mkdir(parents=True, exist_ok=True)
    chroma_path = storage_path / "chroma"
    docstore_path = storage_path / _DOCSTORE_FILENAME

    if reset:
        client = chromadb.PersistentClient(path=str(chroma_path))
        try:
            client.delete_collection(COLLECTION_NAME)
            print("  [RESET] ChromaDB collection deleted.")
        except Exception as e:
            print(f"  [RESET] Warning: could not delete collection: {e}")
        docstore_path.unlink(missing_ok=True)
        print("  [RESET] Docstore cleared.")

    client = chromadb.PersistentClient(path=str(chroma_path))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    vector_store = ChromaVectorStore(chroma_collection=collection)

    docstore = (
        SimpleDocumentStore.from_persist_path(str(docstore_path))
        if docstore_path.exists()
        else SimpleDocumentStore()
    )
    pipeline = _build_pipeline(vector_store, docstore)

    catalog = _load_catalog(catalog_path)
    results: dict[str, int] = {}
    toc_cache: dict[str, list[str]] = {}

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
        toc_cache[entry["id"]] = _extract_toc(pdf_path)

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
    toc_cache_path = storage_path / _TOC_CACHE_FILENAME
    toc_cache_path.write_text(json.dumps(toc_cache, ensure_ascii=False, indent=2))
    return results

"""Full ingestion pipeline: extract → chunk → embed → store.

Usage:
    PYTHONPATH=. uv run python scripts/run_pipeline.py            # ingest all PDFs
    PYTHONPATH=. uv run python scripts/run_pipeline.py --query "your question"

Versioning logic per PDF:
    - Already indexed with same content → skip
    - Content changed (new version) → delete + reindex
    - New document → index and register
"""

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
CATALOG_PATH = Path("data/_metadata/index.json")
TOP_K = int(os.getenv("RETRIEVAL_K", "3"))


def _load_catalog() -> list[dict]:
    if not CATALOG_PATH.exists():
        raise FileNotFoundError(f"Catalog not found: {CATALOG_PATH}")
    return json.loads(CATALOG_PATH.read_text())["manuals"]


def _pdf_path(entry: dict) -> Path:
    return Path("data") / "manuals" / entry["path"]


def ingest(store, tracker, extractor, chunker, embedder, pdf_path: Path) -> None:
    from src.storage.vectorstore import text_hash

    source_id = pdf_path.stem
    print(f"\n[{source_id}]")

    result = extractor.extract(pdf_path)
    h = text_hash(result.full_text)

    if tracker.is_current(source_id, h):
        print(f"  already indexed ({tracker._data[source_id]['chunks']} chunks) — skip")
        return

    if tracker.exists(source_id):
        print("  content changed — deleting old index")
        store.delete(source_id)
        tracker.remove(source_id)

    chunks = chunker.chunk(result)
    embedded = embedder.embed(chunks)
    n = store.add(embedded)
    tracker.update(source_id, h, n, embedded.model_name)
    print(f"  indexed {n} chunks  (pages: {result.total_pages})")


def query(store, embedder, question: str) -> None:
    print(f"\nQuery: {question!r}\n")
    vec = embedder.embed_query(question)
    chunks = store.query(vec, k=TOP_K)

    if not chunks:
        print("No results found.")
        return

    for rank, chunk in enumerate(chunks, 1):
        preview = chunk.text[:200].replace("\n", " ")
        print(f"  [{rank}] {chunk.source_path.name}  p.{chunk.page_start}-{chunk.page_end}")
        print(f"      {preview}…\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", "-q", help="Question to ask after ingestion")
    parser.add_argument(
        "--pdf",
        help="Ingest a single PDF by path instead of all catalog PDFs",
    )
    args = parser.parse_args()

    from src.ingestion.chunker import RecursiveChunker
    from src.ingestion.embeddings import E5Embedder
    from src.ingestion.extraction import HybridExtractor
    from src.storage.vectorstore import ChromaStore, IndexTracker

    extractor = HybridExtractor()
    chunker = RecursiveChunker()
    embedder = E5Embedder()
    store = ChromaStore(STORAGE_PATH)
    tracker = IndexTracker(STORAGE_PATH / "index.json")

    if args.pdf:
        pdf_path = Path(args.pdf)
        if not pdf_path.exists():
            print(f"Error: file not found: {pdf_path}", file=sys.stderr)
            sys.exit(1)
        ingest(store, tracker, extractor, chunker, embedder, pdf_path)
    else:
        catalog = _load_catalog()
        missing = [e for e in catalog if not _pdf_path(e).exists()]
        if missing:
            ids = ", ".join(e["id"] for e in missing)
            print(f"Warning: PDFs not found locally (skipping): {ids}")
        available = [e for e in catalog if _pdf_path(e).exists()]
        if not available:
            print("No PDFs available to ingest.", file=sys.stderr)
            sys.exit(1)
        for entry in available:
            ingest(store, tracker, extractor, chunker, embedder, _pdf_path(entry))

    if args.query:
        query(store, embedder, args.query)


if __name__ == "__main__":
    main()

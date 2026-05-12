"""Ingest all PDFs from the catalog into ChromaDB.

Skips documents whose content has not changed since the last run.

Usage:
    PYTHONPATH=. uv run python scripts/run_ingest.py
    PYTHONPATH=. uv run python scripts/run_ingest.py --reset   # wipe and re-index from scratch
"""

import argparse

from src.services.rag_service import RAGService


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe ChromaDB and docstore, then re-index everything from scratch",
    )
    args = parser.parse_args()

    print("Starting ingestion...\n")
    result = RAGService().ingest(reset=args.reset)

    print(f"\nDone. {result.document_count} documents indexed.")
    print(f"Total chunks: {result.total_chunks}")


if __name__ == "__main__":
    main()

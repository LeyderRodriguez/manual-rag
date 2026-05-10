"""Ingest all PDFs from the catalog into ChromaDB.

Skips documents whose content has not changed since the last run.

Usage:
    PYTHONPATH=. uv run python scripts/run_ingest.py
    PYTHONPATH=. uv run python scripts/run_ingest.py --reset   # wipe and re-index from scratch
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
CATALOG_PATH = Path("data/_metadata/index.json")
MANUALS_BASE = Path("data/manuals")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe ChromaDB and docstore, then re-index everything from scratch",
    )
    args = parser.parse_args()

    from src.ingestion.pipeline import ingest_catalog

    print("Starting ingestion...\n")
    results = ingest_catalog(
        catalog_path=CATALOG_PATH,
        manuals_base=MANUALS_BASE,
        storage_path=STORAGE_PATH,
        reset=args.reset,
    )

    print(f"\nDone. {len(results)} documents indexed.")
    total_chunks = sum(results.values())
    print(f"Total chunks: {total_chunks}")


if __name__ == "__main__":
    main()

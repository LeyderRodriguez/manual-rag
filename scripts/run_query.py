"""Query the RAG system with a single natural language question.

Requires the vectorstore to be populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run python scripts/run_query.py "your question here"
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --k 5
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --show-chunks
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --permissive
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --model llama-3.1-8b-instant
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from llama_index.core.schema import QueryBundle

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question", help="Question to ask")
    parser.add_argument("--k", type=int, default=3, help="Number of chunks to retrieve (default: 3)")
    parser.add_argument("--show-chunks", action="store_true", help="Print retrieved chunks before the answer")
    parser.add_argument("--model", default=None, help="Override Groq model (default: llama-3.3-70b-versatile)")
    parser.add_argument("--permissive", action="store_true", help="Allow LLM to use its own knowledge when context is insufficient")
    args = parser.parse_args()

    from src.query.engine import DEFAULT_MODEL, build_query_engine
    from src.storage.store import get_index

    index = get_index(STORAGE_PATH)
    engine = build_query_engine(
        index,
        k=args.k,
        permissive=args.permissive,
        model=args.model or DEFAULT_MODEL,
    )

    qb = QueryBundle(query_str=args.question)
    if args.show_chunks:
        nodes = engine.retrieve(qb)
        if not nodes:
            print("No relevant chunks found. Make sure the vectorstore is populated.")
            return
        print(f"\nRetrieved {len(nodes)} chunks:")
        for i, node_with_score in enumerate(nodes, 1):
            meta = node_with_score.node.metadata
            doc = meta.get("doc_id", "?")
            page = meta.get("source", "?")
            score = node_with_score.score or 0.0
            preview = node_with_score.node.text[:150].replace("\n", " ")
            print(f"  [{i}] {doc} p.{page}  (score={score:.3f})")
            print(f"      {preview}…")
        print()
        response = engine.synthesize(qb, nodes)
    else:
        response = engine.query(args.question)

    if not response.source_nodes:
        print("No relevant chunks found. Make sure the vectorstore is populated.")
        return

    print(f"\n{response}\n")

    sources = []
    seen: set = set()
    for node_with_score in response.source_nodes:
        meta = node_with_score.node.metadata
        doc = meta.get("doc_id", "?")
        page = meta.get("source", "?")
        key = (doc, str(page))
        if key not in seen:
            seen.add(key)
            sources.append(f"[{doc}, p.{page}]")
    print("Sources:")
    for s in sources:
        print(f"  {s}")


if __name__ == "__main__":
    main()

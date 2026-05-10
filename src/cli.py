"""Interactive CLI for querying technical manuals via the RAG pipeline."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from llama_index.core.schema import QueryBundle

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
DEFAULT_K = 3


def _print_header() -> None:
    print("=" * 60)
    print("  Manual RAG — Technical Manuals Query System")
    print("  Documents: Nachi · Siemens S7-1200 · MindVision · OPC UA")
    print("  Type your question, or 'exit' / Ctrl+C to quit.")
    print(f"  Retrieving top-{DEFAULT_K} chunks per query.")
    print("=" * 60)
    print()


def _format_sources(source_nodes: list) -> str:
    seen: set = set()
    parts = []
    for node_with_score in source_nodes:
        meta = node_with_score.node.metadata
        doc = meta.get("doc_id", "?")
        page = meta.get("source", "?")
        key = (doc, str(page))
        if key not in seen:
            seen.add(key)
            parts.append(f"[{doc}, p.{page}]")
    return "  " + "\n  ".join(parts)


def run(k: int = DEFAULT_K, show_chunks: bool = False, model: str | None = None, permissive: bool = False) -> None:
    from src.query.engine import DEFAULT_MODEL, build_query_engine
    from src.storage.store import get_index

    index = get_index(STORAGE_PATH)
    engine = build_query_engine(
        index,
        k=k,
        permissive=permissive,
        model=model or DEFAULT_MODEL,
    )

    _print_header()

    while True:
        try:
            question = input("Question: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye.")
            sys.exit(0)

        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            print("Bye.")
            sys.exit(0)

        qb = QueryBundle(query_str=question)
        if show_chunks:
            nodes = engine.retrieve(qb)
            if not nodes:
                print("No relevant chunks found. Make sure the vectorstore is populated.\n")
                continue
            print(f"\nRetrieved {len(nodes)} chunks:")
            for i, node_with_score in enumerate(nodes, 1):
                meta = node_with_score.node.metadata
                doc = meta.get("doc_id", "?")
                page = meta.get("source", "?")
                score = node_with_score.score or 0.0
                preview = node_with_score.node.text[:120].replace("\n", " ")
                print(f"  [{i}] {doc} p.{page}  (score={score:.3f})")
                print(f"      {preview}…")
            response = engine.synthesize(qb, nodes)
        else:
            response = engine.query(question)

        if not response.source_nodes:
            print("No relevant chunks found. Make sure the vectorstore is populated.\n")
            continue

        print(f"\n{response}\n")
        print(f"Sources:\n{_format_sources(response.source_nodes)}\n")

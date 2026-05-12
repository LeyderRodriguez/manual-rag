"""Entrypoint for the Manual RAG system.

Usage:
    uv run python main.py                           interactive query loop
    uv run python main.py query "question"          one-shot query
    uv run python main.py ingest [--reset]          re-index all PDFs
    uv run python main.py add-manual <pdf_path>     add a new manual

Legacy (no subcommand):
    uv run python main.py "question"                one-shot query (deprecated)
"""

import argparse
import logging
import sys

from src.adapters.cli import run_add_manual, run_ingest, run_interactive, run_once
from src.services.rag_service import RAGService


def main() -> None:
    # Legacy support: if first arg isn't a known subcommand, inject "query"
    known = {"query", "ingest", "add-manual", "-h", "--help"}
    if len(sys.argv) >= 2:
        first = sys.argv[1]
        if first not in known and not first.startswith("-"):
            sys.argv.insert(1, "query")

    parser = argparse.ArgumentParser(description="Query technical manuals via RAG.")
    sub = parser.add_subparsers(dest="command")

    # query subcommand
    query_parser = sub.add_parser("query", help="Query the RAG system")
    query_parser.add_argument("question", nargs="?", help="Question to ask")
    query_parser.add_argument("--k", type=int, default=3)
    query_parser.add_argument("--model", default=None)
    query_parser.add_argument("--permissive", action="store_true")
    query_parser.add_argument("--verbose", action="store_true")

    # ingest subcommand
    ingest_parser = sub.add_parser("ingest", help="Re-index all PDFs from the catalog")
    ingest_parser.add_argument("--reset", action="store_true")

    # add-manual subcommand
    add_parser = sub.add_parser("add-manual", help="Add a new manual to the catalog")
    add_parser.add_argument("pdf_path", help="Path to the PDF file")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if getattr(args, "verbose", False) else logging.WARNING
    )

    service = RAGService(
        k=getattr(args, "k", 3),
        model=getattr(args, "model", None),
        permissive=getattr(args, "permissive", False),
    )

    if args.command == "query":
        if args.question:
            run_once(service, args.question)
        else:
            run_interactive(service, k=args.k)
    elif args.command == "ingest":
        run_ingest(service, reset=args.reset)
    elif args.command == "add-manual":
        run_add_manual(service, args.pdf_path)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()

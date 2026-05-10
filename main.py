"""Entrypoint for the Manual RAG system.

Usage:
    uv run python main.py                        # interactive loop
    uv run python main.py "your question"        # one-shot query
    uv run python main.py "question" --k 5
    uv run python main.py "question" --model llama-3.1-8b-instant
    uv run python main.py "question" --permissive
"""

import argparse
import logging

from src.adapters.cli import run_interactive, run_once
from src.services.rag_service import RAGService


def main() -> None:
    parser = argparse.ArgumentParser(description="Query technical manuals via RAG.")
    parser.add_argument("question", nargs="?", help="Question to ask (omit for interactive mode)")
    parser.add_argument("--k", type=int, default=3, help="Chunks to retrieve (default: 3)")
    parser.add_argument("--model", default=None, help="Groq model override (default: llama-3.3-70b-versatile)")
    parser.add_argument("--permissive", action="store_true", help="Allow LLM to use its own knowledge when context is insufficient")
    parser.add_argument("--verbose", action="store_true", help="Show internal logs (HTTP requests, retriever details)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    service = RAGService(k=args.k, model=args.model, permissive=args.permissive)

    if args.question:
        run_once(service, args.question)
    else:
        run_interactive(service, k=args.k)


if __name__ == "__main__":
    main()

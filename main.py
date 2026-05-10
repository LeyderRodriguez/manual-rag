"""Entrypoint for the Manual RAG interactive CLI.

Usage:
    PYTHONPATH=. uv run python main.py
    PYTHONPATH=. uv run python main.py --k 5
    PYTHONPATH=. uv run python main.py --show-chunks
    PYTHONPATH=. uv run python main.py --model llama-3.1-8b-instant
"""

import argparse

from src.cli import run


def main() -> None:
    parser = argparse.ArgumentParser(description="Query technical manuals interactively.")
    parser.add_argument("--k", type=int, default=3, help="Chunks to retrieve per query (default: 3)")
    parser.add_argument("--show-chunks", action="store_true", help="Print retrieved chunks before each answer")
    parser.add_argument("--model", default=None, help="Override Groq model (default: llama-3.3-70b-versatile)")
    parser.add_argument("--permissive", action="store_true", help="Allow LLM to use its own knowledge when context is insufficient (with disclaimer)")
    args = parser.parse_args()

    run(k=args.k, show_chunks=args.show_chunks, model=args.model, permissive=args.permissive)


if __name__ == "__main__":
    main()

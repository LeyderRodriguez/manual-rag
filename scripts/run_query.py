"""Query the RAG system with a natural language question.

Requires the vectorstore to be populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run python scripts/run_query.py "your question here"
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --k 5
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --show-chunks
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question", help="Question to ask")
    parser.add_argument("--k", type=int, default=3, help="Number of chunks to retrieve (default: 3)")
    parser.add_argument("--show-chunks", action="store_true", help="Print retrieved chunks before the answer")
    parser.add_argument("--model", default=None, help="Override Groq model (default: from GroqLLM)")
    parser.add_argument("--permissive", action="store_true", help="Allow LLM to use its own knowledge when context is insufficient (with disclaimer)")
    args = parser.parse_args()

    from src.ingestion.embeddings import E5Embedder
    from src.query.llm import GroqLLM
    from src.query.prompts import PROMPT_PERMISSIVE, PROMPT_STRICT
    from src.query.retrieval import Retriever
    from src.storage.vectorstore import ChromaStore

    store = ChromaStore(STORAGE_PATH)
    embedder = E5Embedder()
    retriever = Retriever(store, embedder, k=args.k)
    llm_kwargs: dict = {"system_prompt": PROMPT_PERMISSIVE if args.permissive else PROMPT_STRICT}
    if args.model:
        llm_kwargs["model"] = args.model
    llm = GroqLLM(**llm_kwargs)

    chunks = retriever.retrieve(args.question)

    if not chunks:
        print("No relevant chunks found. Make sure the vectorstore is populated.")
        return

    if args.show_chunks:
        print(f"\nRetrieved {len(chunks)} chunks:")
        for i, chunk in enumerate(chunks, 1):
            preview = chunk.text[:150].replace("\n", " ")
            print(f"  [{i}] {chunk.source_path.name} p.{chunk.page_start}-{chunk.page_end}")
            print(f"      {preview}…")
        print()

    response = llm.generate(args.question, chunks)

    print(f"\n{response.answer}\n")


if __name__ == "__main__":
    main()

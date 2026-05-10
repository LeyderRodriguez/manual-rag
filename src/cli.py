"""Interactive CLI for querying technical manuals via the RAG pipeline."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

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


def run(k: int = DEFAULT_K, show_chunks: bool = False, model: str | None = None, permissive: bool = False) -> None:
    from src.ingestion.embeddings import E5Embedder
    from src.query.llm import GroqLLM
    from src.query.prompts import PROMPT_PERMISSIVE, PROMPT_STRICT
    from src.query.retrieval import Retriever
    from src.storage.vectorstore import ChromaStore

    store = ChromaStore(STORAGE_PATH)
    embedder = E5Embedder()
    retriever = Retriever(store, embedder, k=k)
    llm_kwargs: dict = {"system_prompt": PROMPT_PERMISSIVE if permissive else PROMPT_STRICT}
    if model:
        llm_kwargs["model"] = model
    llm = GroqLLM(**llm_kwargs)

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

        chunks = retriever.retrieve(question)
        if not chunks:
            print("No relevant chunks found. Make sure the vectorstore is populated.\n")
            continue

        if show_chunks:
            print(f"\nRetrieved {len(chunks)} chunks:")
            for i, chunk in enumerate(chunks, 1):
                preview = chunk.text[:120].replace("\n", " ")
                print(f"  [{i}] {chunk.source_path.name} p.{chunk.page_start}-{chunk.page_end}")
                print(f"      {preview}…")

        response = llm.generate(question, chunks)
        print(f"\n{response.answer}\n")

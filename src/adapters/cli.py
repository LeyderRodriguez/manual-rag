"""CLI adapter — interactive loop and one-shot query.

The only import from the application is RAGService and core models.
No LlamaIndex, no ChromaDB, no infrastructure details here.
"""

import sys

from src.core.models import Answer
from src.services.rag_service import RAGService


def _print_header(k: int) -> None:
    print("=" * 60)
    print("  Manual RAG — Technical Manuals Query System")
    print("  Documents: Nachi · Siemens S7-1200 · MindVision · OPC UA")
    print("  Type your question, or 'exit' / Ctrl+C to quit.")
    print(f"  Retrieving top-{k} chunks per query.")
    print("=" * 60)
    print()


def _print_answer(answer: Answer) -> None:
    print(f"\n{answer.text}\n")
    if answer.sources:
        print("Sources:")
        for s in answer.sources:
            print(f"  [{s.doc_id}, p.{s.page}]")
    print()


def run_interactive(service: RAGService, k: int) -> None:
    _print_header(k)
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

        answer = service.query(question)
        if not answer.sources:
            print("No relevant chunks found. Make sure the vectorstore is populated.\n")
            continue
        _print_answer(answer)


def run_once(service: RAGService, question: str) -> None:
    answer = service.query(question)
    if not answer.sources:
        print("No relevant chunks found. Make sure the vectorstore is populated.")
        return
    _print_answer(answer)

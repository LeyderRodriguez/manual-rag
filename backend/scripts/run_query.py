"""Query the RAG system with a single natural language question.

Requires the vectorstore to be populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run python scripts/run_query.py "your question here"
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --k 5
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --show-chunks
    PYTHONPATH=. uv run python scripts/run_query.py "your question" --model llama-3.1-8b-instant
"""

import argparse

from src.services.rag_service import RAGService


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question", help="Question to ask")
    parser.add_argument("--k", type=int, default=3, help="Number of chunks to retrieve (default: 3)")
    parser.add_argument("--show-chunks", action="store_true", help="Print retrieved chunks before the answer")
    parser.add_argument("--model", default=None, help="Override Groq model (default: llama-3.3-70b-versatile)")
    parser.add_argument("--permissive", action="store_true", help="Allow LLM to use its own knowledge when context is insufficient")
    parser.add_argument("--manufacturer", default=None, help="Scope retrieval to one manufacturer (e.g. nachi, siemens, mindvision)")
    args = parser.parse_args()

    service = RAGService(k=args.k, model=args.model, permissive=args.permissive)
    answer = service.query(args.question, manufacturer=args.manufacturer)

    if not answer.sources:
        print("No relevant chunks found. Make sure the vectorstore is populated.")
        return

    if args.show_chunks:
        print(f"\nRetrieved {len(answer.sources)} chunks:")
        for i, s in enumerate(answer.sources, 1):
            preview = s.text[:150].replace("\n", " ")
            print(f"  [{i}] {s.doc_id} p.{s.page}  (score={s.score:.3f})")
            print(f"      {preview}…")
        print()

    print(f"\n{answer.text}\n")
    print("Sources:")
    for s in answer.sources:
        print(f"  [{s.doc_id}, p.{s.page}]")


if __name__ == "__main__":
    main()

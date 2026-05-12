"""Evaluate RAG pipeline quality against a known Q&A benchmark.

Tests retrieval (Hit@k) and LLM generation quality across 20 questions
covering all 4 documents in EN, ES, and DE, including 1 cross-lingual case.

Requires the vectorstore to be populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run python scripts/eval_retrieval.py
    PYTHONPATH=. uv run python scripts/eval_retrieval.py --k 5
    PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm
"""

import argparse
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
QA_SET_PATH = Path("data/eval/qa_set.json")


def _load_qa_set(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass
class EvalResult:
    qa_id: str
    question: str
    expected: str
    expected_page: int
    hit: bool
    answer: str
    latency: float


def check_hit(nodes, expected_page: int) -> bool:
    for node in nodes:
        try:
            if int(node.metadata.get("source", -1)) == expected_page:
                return True
        except (ValueError, TypeError):
            pass
    return False


def run_eval(k: int, run_llm: bool, qa_set: list[dict]) -> None:
    from llama_index.core.retrievers import VectorIndexRetriever
    from src.infrastructure.storage.store import get_index

    index = get_index(STORAGE_PATH)
    retriever = VectorIndexRetriever(index=index, similarity_top_k=k)
    llm_engine = None
    if run_llm:
        from src.infrastructure.query.engine import build_query_engine
        llm_engine = build_query_engine(index, k=k)

    results: list[EvalResult] = []
    sep = "=" * 80

    for qa in qa_set:
        print(f"\n{sep}")
        print(f"[{qa['id']}]  [{qa['lang']}]  {qa['question']}")
        print(f"Expected: {qa['expected']}  (p.{qa['expected_page']})")

        nodes = retriever.retrieve(qa["question"])
        hit = check_hit(nodes, qa["expected_page"])

        print(f"\nRetrieved chunks (k={k})  Hit@{k}: {'✓' if hit else '✗'}")
        for i, node in enumerate(nodes, 1):
            meta = node.metadata
            page = meta.get("source", "?")
            doc = meta.get("doc_id", meta.get("file_path", "?"))
            marker = " ◀" if str(qa["expected_page"]) == str(page) else ""
            preview = node.text[:100].replace("\n", " ")
            print(f"  [{i}] {doc} p.{page}{marker}")
            print(f"      {preview}…")

        answer = ""
        latency = 0.0
        if run_llm and llm_engine:
            t0 = time.perf_counter()
            response = llm_engine.query(qa["question"])
            latency = time.perf_counter() - t0
            answer = str(response)
            print(f"\nAnswer ({latency:.1f}s):\n{answer}")
        else:
            print("\n[LLM skipped — use without --no-llm to generate answers]")

        results.append(
            EvalResult(
                qa_id=qa["id"],
                question=qa["question"],
                expected=qa["expected"],
                expected_page=qa["expected_page"],
                hit=hit,
                answer=answer,
                latency=latency,
            )
        )

    _print_summary(results, k, run_llm, qa_set)


def _print_summary(results: list[EvalResult], k: int, run_llm: bool, qa_set: list[dict] | None = None) -> None:
    sep = "=" * 80
    print(f"\n{sep}")
    print(f"SUMMARY  (k={k})")
    print(sep)

    hits = sum(1 for r in results if r.hit)
    total = len(results)

    header = f"{'ID':<6} {'Hit':>4}  {'Expected':<35} {'Page':>5}"
    if run_llm:
        header += f"  {'Latency':>8}"
    print(header)
    print("-" * len(header))

    for r in results:
        hit_str = "✓" if r.hit else "✗"
        expected_short = r.expected[:33] + ".." if len(r.expected) > 35 else r.expected
        row = f"{r.qa_id:<6} {hit_str:>4}  {expected_short:<35} {r.expected_page:>5}"
        if run_llm:
            row += f"  {r.latency:>7.1f}s"
        print(row)

    print("-" * len(header))
    print(f"Hit@{k}: {hits}/{total} ({hits/total*100:.0f}%)")
    if run_llm:
        avg_latency = sum(r.latency for r in results) / total
        print(f"Avg latency: {avg_latency:.1f}s")
    print(sep)
    print("REVIEW: manually verify each answer against the expected value above.")
    print(sep)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=3, help="Number of chunks to retrieve (default: 3)")
    parser.add_argument("--no-llm", action="store_true", help="Skip LLM generation, evaluate retrieval only")
    args = parser.parse_args()

    qa_set = _load_qa_set(QA_SET_PATH)
    run_eval(k=args.k, run_llm=not args.no_llm, qa_set=qa_set)


if __name__ == "__main__":
    main()

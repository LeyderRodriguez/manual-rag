"""Evaluate RAG answers against a set of known-answer questions.

Usage:
    PYTHONPATH=. uv run python scripts/run_eval_questions.py
    PYTHONPATH=. uv run python scripts/run_eval_questions.py --questions data/eval/nachi_safety_questions.json
    PYTHONPATH=. uv run python scripts/run_eval_questions.py --model llama-3.3-70b-versatile
"""

import argparse
import json
import sys
from pathlib import Path

from src.services.rag_service import RAGService


def load_questions(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    return text.lower().strip()


def check_keywords(answer: str, expected: list[str], not_expected: list[str]) -> tuple[bool, list[str], list[str]]:
    answer_lower = normalize(answer)
    found = [kw for kw in expected if normalize(kw) in answer_lower]
    found_not = [kw for kw in not_expected if normalize(kw) in answer_lower]
    all_expected_found = len(found) == len(expected)
    no_forbidden_found = len(found_not) == 0
    return all_expected_found and no_forbidden_found, found, found_not


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate RAG answers against known-answer questions")
    parser.add_argument(
        "--questions",
        default="data/eval/nachi_safety_questions.json",
        help="Path to questions JSON file (default: data/eval/nachi_safety_questions.json)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="LLM model to use (default: GROQ_MODEL env var)",
    )
    parser.add_argument(
        "--manufacturer",
        default=None,
        help="Scope to a specific manufacturer",
    )
    parser.add_argument(
        "--k",
        type=int,
        default=10,
        help="Number of chunks to retrieve (default: 10)",
    )
    args = parser.parse_args()

    questions_path = Path(args.questions)
    if not questions_path.exists():
        print(f"Error: questions file not found: {questions_path}")
        sys.exit(1)

    questions = load_questions(questions_path)
    print(f"Loaded {len(questions)} questions from {questions_path}\n")

    service = RAGService(model=args.model, k=args.k)

    results = []
    passed = 0
    failed = 0

    sep = "─" * 80

    for q in questions:
        qid = q["id"]
        question = q["question"]
        expected = q.get("expected_keywords", [])
        not_expected = q.get("expected_not_keywords", [])
        category = q.get("category", "unknown")

        print(sep)
        print(f"[{qid}] ({category}) {question}")
        print(sep)

        answer = service.query(question, manufacturer=args.manufacturer)

        ok, found, found_not = check_keywords(answer.text, expected, not_expected)

        results.append({
            "id": qid,
            "question": question,
            "category": category,
            "answer": answer.text,
            "sources": [{"doc_id": s.doc_id, "page": s.page, "score": s.score} for s in answer.sources],
            "expected_keywords": expected,
            "expected_not_keywords": not_expected,
            "keywords_found": found,
            "keywords_not_expected_found": found_not,
            "passed": ok,
        })

        if ok:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"
            reasons = []
            if len(found) < len(expected):
                missing = set(expected) - set(found)
                reasons.append(f"missing keywords: {missing}")
            if found_not:
                reasons.append(f"forbidden keywords found: {found_not}")
            print(f"  >> {'; '.join(reasons)}")

        print(f"  >> {status}")
        if expected:
            print(f"  >> expected keywords: {found} / {expected}")
        print()

    print("=" * 80)
    print(f"RESULTS: {passed} passed / {failed} failed / {len(results)} total")
    print(f"PASS RATE: {passed / len(results) * 100:.1f}%")
    print("=" * 80)

    summary_path = questions_path.with_suffix(".results.json")
    summary_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDetailed results saved to: {summary_path}")


if __name__ == "__main__":
    main()

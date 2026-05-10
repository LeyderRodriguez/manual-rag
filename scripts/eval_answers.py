"""Evaluate RAG answer quality using RAGAS collections metrics.

Metrics measured (scored per sample, then averaged):
  - faithfulness:      is the answer grounded in retrieved context? (no hallucination)
  - context_precision: are retrieved chunks relevant to the question?
  - context_recall:    does retrieved context cover the expected answer?

Uses two separate Groq models to avoid competing for the same rate limit bucket:
  - --model:       engine (RAG answers) — default llama-3.1-8b-instant    (30 RPM, 14.4K RPD)
  - --ragas-model: RAGAS evaluation     — default llama-3.3-70b-versatile (30 RPM,  1K RPD)

RAGAS 0.4.3 collections metrics use score() directly (not evaluate()),
via Groq's OpenAI-compatible API endpoint.

Requires vectorstore populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run --group eval python scripts/eval_answers.py --smoke   # 1 question, saves quota
    PYTHONPATH=. uv run --group eval python scripts/eval_answers.py            # full 6-question set
    PYTHONPATH=. uv run --group eval python scripts/eval_answers.py --k 5
    PYTHONPATH=. uv run --group eval python scripts/eval_answers.py --ragas-model qwen/qwen3-32b
"""

import argparse
import json
import os
import warnings
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
QA_SET_PATH = Path("data/eval/qa_set.json")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Full eval set — one per language (EN, ES, DE) + cross-lingual + edge cases
EVAL_IDS_FULL = {"N1", "S1", "S3", "M1", "O1", "SC1"}

# Smoke test: single clean question (EN, faith=1.0 baseline) — use with --smoke
EVAL_IDS_SMOKE = {"SC1"}


def _avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=3, help="Chunks to retrieve per query (default: 3)")
    parser.add_argument(
        "--model",
        default="llama-3.1-8b-instant",
        help="Groq model for the RAG engine (default: llama-3.1-8b-instant)",
    )
    parser.add_argument(
        "--ragas-model",
        default="llama-3.3-70b-versatile",
        help="Groq model for RAGAS evaluation (default: llama-3.3-70b-versatile, separate rate limit bucket)",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run smoke test with a single question only (saves API quota)",
    )
    args = parser.parse_args()

    warnings.filterwarnings("ignore", category=DeprecationWarning)

    from openai import AsyncOpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import ContextPrecision, ContextRecall, Faithfulness

    from src.infrastructure.query.engine import build_query_engine
    from src.infrastructure.storage.store import get_index

    eval_ids = EVAL_IDS_SMOKE if args.smoke else EVAL_IDS_FULL
    qa_set = [
        q for q in json.loads(QA_SET_PATH.read_text(encoding="utf-8"))
        if q["id"] in eval_ids
    ]
    ragas_model = args.ragas_model
    print(f"Evaluating {len(qa_set)} questions  |  engine: {args.model}  |  ragas: {ragas_model}  |  k={args.k}\n")

    index = get_index(STORAGE_PATH)
    engine = build_query_engine(index, k=args.k, model=args.model)

    # RAGAS uses a separate model to avoid competing for the same Groq rate limit bucket.
    # AsyncOpenAI is required — Groq via OpenAI-compatible endpoint.
    groq_client = AsyncOpenAI(api_key=os.environ["GROQ_API_KEY"], base_url=GROQ_BASE_URL)
    ragas_llm = llm_factory(ragas_model, client=groq_client)
    faithfulness_metric = Faithfulness(llm=ragas_llm)
    precision_metric = ContextPrecision(llm=ragas_llm)
    recall_metric = ContextRecall(llm=ragas_llm)

    rows: list[dict] = []
    for qa in qa_set:
        print(f"  [{qa['id']}] {qa['question'][:65]}...")
        response = engine.query(qa["question"])
        answer = str(response)
        contexts = [n.node.text for n in response.source_nodes]

        if not contexts:
            print(f"         SKIP — no chunks retrieved (rate limit or filter issue)")
            continue

        f = faithfulness_metric.score(
            user_input=qa["question"], response=answer, retrieved_contexts=contexts
        )
        p = precision_metric.score(
            user_input=qa["question"], reference=qa["expected"], retrieved_contexts=contexts,
        )
        r = recall_metric.score(
            user_input=qa["question"], retrieved_contexts=contexts, reference=qa["expected"],
        )
        rows.append({
            "id": qa["id"],
            "faithfulness": f.value,
            "context_precision": p.value,
            "context_recall": r.value,
        })
        print(f"         faith={f.value:.2f}  precision={p.value:.2f}  recall={r.value:.2f}")

    faith_scores = [r["faithfulness"] for r in rows]
    prec_scores = [r["context_precision"] for r in rows]
    rec_scores = [r["context_recall"] for r in rows]

    print("\n" + "=" * 55)
    print(f"  faithfulness:      {_avg(faith_scores):.3f}")
    print(f"  context_precision: {_avg(prec_scores):.3f}")
    print(f"  context_recall:    {_avg(rec_scores):.3f}")
    print("=" * 55)
    print("\nMetric guide:")
    print("  faithfulness:      1.0 = fully grounded  |  0.0 = hallucination")
    print("  context_precision: 1.0 = all retrieved chunks relevant")
    print("  context_recall:    1.0 = context covers expected answer fully")


if __name__ == "__main__":
    main()

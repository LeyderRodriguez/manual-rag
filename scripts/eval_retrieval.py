"""Evaluate RAG pipeline quality against a known Q&A benchmark.

Tests retrieval (Hit@k) and LLM generation quality across 17 questions
covering all 4 documents in EN, ES, and DE, including 1 cross-lingual case.

Requires the vectorstore to be populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run python scripts/eval_retrieval.py
    PYTHONPATH=. uv run python scripts/eval_retrieval.py --k 5
    PYTHONPATH=. uv run python scripts/eval_retrieval.py --no-llm
"""

import argparse
import os
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))

QA_SET = [
    # --- Nachi (EN → EN) ---
    {
        "id": "N1",
        "question": "What are the storage temperature limits for maintenance parts?",
        "expected": "-10 to +50°C",
        "expected_page": 18,
        "source": "nachi",
        "lang": "EN",
    },
    {
        "id": "N2",
        "question": "What are the storage humidity requirements for maintenance parts?",
        "expected": "20 to 85% RH",
        "expected_page": 18,
        "source": "nachi",
        "lang": "EN",
    },
    {
        "id": "N3",
        "question": "What is the fuse rating of F2 on the Standard IO board (UM469)?",
        "expected": "HM10",
        "expected_page": 19,
        "source": "nachi",
        "lang": "EN",
    },
    {
        "id": "N4",
        "question": "How many persons must perform inspection operations, and what is each role?",
        "expected": "2 or more — one operator, one monitor",
        "expected_page": 5,
        "source": "nachi",
        "lang": "EN",
    },
    # --- Siemens (ES → ES) ---
    {
        "id": "S1",
        "question": "¿Qué versiones de STEP 7 son compatibles con el S7-1200?",
        "expected": "V13 Basic y Professional",
        "expected_page": 3,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S2",
        "question": "¿Cuál es la versión de firmware del S7-1200 documentada en este manual?",
        "expected": "V4.0",
        "expected_page": 3,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S3",
        "question": "¿Cuál es la profundidad máxima de anidamiento de bloques desde un OB de ciclo en el S7-1200?",
        "expected": "16",
        "expected_page": 25,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S4",
        "question": "¿Cuántos bloques en total puede contener un programa S7-1200?",
        "expected": "1024 (OB + FB + FC + DB)",
        "expected_page": 25,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S5",
        "question": "¿Cuántos módulos de señales (SM) soporta la CPU 1214C?",
        "expected": "8",
        "expected_page": 24,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S6",
        "question": "¿Cuántos puertos PROFINET tiene la CPU 1215C?",
        "expected": "2",
        "expected_page": 24,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S7",
        "question": "¿Cuántos mm de espacio libre se necesitan arriba y abajo del S7-1200 para refrigeración?",
        "expected": "25 mm",
        "expected_page": 50,
        "source": "siemens",
        "lang": "ES",
    },
    {
        "id": "S8",
        "question": "¿En cuánto se reduce la temperatura ambiente máxima al montar el S7-1200 en vertical?",
        "expected": "10°C",
        "expected_page": 50,
        "source": "siemens",
        "lang": "ES",
    },
    # --- Siemens cross-lingual (ES doc → EN question) ---
    {
        "id": "SC1",
        "question": "How many signal modules can the CPU 1214C accommodate?",
        "expected": "8",
        "expected_page": 24,
        "source": "siemens",
        "lang": "EN→ES",
    },
    # --- MindVision (EN → EN) ---
    {
        "id": "M1",
        "question": "What is the parameter range for contrast adjustment?",
        "expected": "-50 to 150, default 0",
        "expected_page": 106,
        "source": "mindvision",
        "lang": "EN",
    },
    {
        "id": "M2",
        "question": "What does DeviceManager.update_device_list() return?",
        "expected": "Number of enumerated devices (dev_num)",
        "expected_page": 13,
        "source": "mindvision",
        "lang": "EN",
    },
    {
        "id": "M3",
        "question": "What is the maximum number of stream channels for GigE cameras?",
        "expected": "1",
        "expected_page": 16,
        "source": "mindvision",
        "lang": "EN",
    },
    # --- OPC UA (DE → DE) ---
    {
        "id": "O1",
        "question": "Welchen Standard-Port verwendet der OPC UA Server des Nachi-Controllers?",
        "expected": "16664",
        "expected_page": 8,
        "source": "opcua",
        "lang": "DE",
    },
    {
        "id": "O2",
        "question": "Wie viele Digital-Inputs stellt die OPC UA Schnittstelle bereit?",
        "expected": "2048",
        "expected_page": 8,
        "source": "opcua",
        "lang": "DE",
    },
    {
        "id": "O3",
        "question": "Wie viele Integer-Variablen gibt es und in welchem Adressbereich?",
        "expected": "50, V201% bis V250%",
        "expected_page": 9,
        "source": "opcua",
        "lang": "DE",
    },
    {
        "id": "O4",
        "question": "Welcher Ethernet-Port des Nachi-Controllers ist immer rechts positioniert?",
        "expected": "Port 1",
        "expected_page": 5,
        "source": "opcua",
        "lang": "DE",
    },
]


@dataclass
class EvalResult:
    qa_id: str
    question: str
    expected: str
    expected_page: int
    hit: bool
    answer: str
    latency: float


def check_hit(chunks, expected_page: int) -> bool:
    return any(c.page_start <= expected_page <= c.page_end for c in chunks)


def run_eval(k: int, run_llm: bool) -> None:
    from src.ingestion.embeddings import E5Embedder
    from src.query.llm import GroqLLM
    from src.query.retrieval import Retriever
    from src.storage.vectorstore import ChromaStore

    store = ChromaStore(STORAGE_PATH)
    embedder = E5Embedder()
    retriever = Retriever(store, embedder, k=k)
    llm = GroqLLM() if run_llm else None

    results: list[EvalResult] = []
    sep = "=" * 80

    for qa in QA_SET:
        print(f"\n{sep}")
        print(f"[{qa['id']}]  [{qa['lang']}]  {qa['question']}")
        print(f"Expected: {qa['expected']}  (p.{qa['expected_page']})")

        chunks = retriever.retrieve(qa["question"])
        hit = check_hit(chunks, qa["expected_page"])

        print(f"\nRetrieved chunks (k={k})  Hit@{k}: {'✓' if hit else '✗'}")
        for i, chunk in enumerate(chunks, 1):
            marker = " ◀" if qa["expected_page"] in range(chunk.page_start, chunk.page_end + 1) else ""
            preview = chunk.text[:100].replace("\n", " ")
            print(f"  [{i}] {chunk.source_path.name} p.{chunk.page_start}-{chunk.page_end}{marker}")
            print(f"      {preview}…")

        answer = ""
        latency = 0.0
        if run_llm and llm:
            t0 = time.perf_counter()
            response = llm.generate(qa["question"], chunks)
            latency = time.perf_counter() - t0
            answer = response.answer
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

    _print_summary(results, k, run_llm)


def _print_summary(results: list[EvalResult], k: int, run_llm: bool) -> None:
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

    run_eval(k=args.k, run_llm=not args.no_llm)


if __name__ == "__main__":
    main()

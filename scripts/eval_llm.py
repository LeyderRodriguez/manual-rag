"""Evaluate Groq LLM models for RAG response quality.

Requires the vectorstore to be populated first:
    PYTHONPATH=. uv run python scripts/run_ingest.py

Usage:
    PYTHONPATH=. uv run python scripts/eval_llm.py
"""

import os
import time
from dataclasses import dataclass

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

STORAGE_PATH = "storage"
K = 3

MODELS = [
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "qwen/qwen3-32b",
]

QA_SET = [
    {
        "id": "nachi_q1",
        "question": "What must be done while performing inspection and maintenance on the robot?",
        "language": "en",
    },
    {
        "id": "siemens_q3",
        "question": "¿Qué tipos de módulos E/S pueden extender el CPU S7-1200?",
        "language": "es",
    },
    {
        "id": "siemens_q4",
        "question": "¿Cuál es la profundidad máxima de anidamiento de bloques en el S7-1200?",
        "language": "es",
    },
    {
        "id": "mindvision_q5",
        "question": "What must be done after calling stream_on() to receive image data?",
        "language": "en",
    },
    {
        "id": "opcua_q7",
        "question": "Welchen Standard-Port verwendet der OPC UA Server des Nachi-Controllers?",
        "language": "de",
    },
    {
        "id": "opcua_q8",
        "question": "Welche Variablentypen stellt die OPC UA Schnittstelle des Nachi-Controllers bereit?",
        "language": "de",
    },
]

SYSTEM_PROMPT = (
    "You are a technical assistant for industrial equipment manuals. "
    "Answer the question using ONLY the provided context. "
    "Respond in the same language as the question. "
    "At the end of your answer, cite your sources as [source, p.X-Y]. "
    "If the context does not contain enough information, say so explicitly."
)


@dataclass
class ModelResult:
    model: str
    qa_id: str
    answer: str
    latency: float


def build_user_message(question: str, chunks) -> str:
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(
            f"[{i}] Source: {chunk.source_path.name}  Pages: {chunk.page_start}-{chunk.page_end}\n"
            f"{chunk.text}"
        )
    context = "\n\n".join(context_parts)
    return f"Context:\n{context}\n\nQuestion: {question}"


def call_model(client: Groq, model: str, question: str, chunks) -> ModelResult:
    user_msg = build_user_message(question, chunks)
    t0 = time.perf_counter()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.1,
        max_tokens=512,
    )
    latency = time.perf_counter() - t0
    answer = response.choices[0].message.content.strip()
    return ModelResult(model=model, qa_id="", answer=answer, latency=latency)


def main() -> None:
    from pathlib import Path

    from src.ingestion.embeddings import E5Embedder
    from src.query.retrieval import Retriever
    from src.storage.vectorstore import ChromaStore

    store = ChromaStore(Path(STORAGE_PATH))
    embedder = E5Embedder()
    retriever = Retriever(store, embedder, k=K)
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    sep = "=" * 80

    for qa in QA_SET:
        print(f"\n{sep}")
        print(f"Q-id: {qa['id']}  [{qa['language'].upper()}]")
        print(f"Question: {qa['question']}")

        chunks = retriever.retrieve(qa["question"])

        print(f"\nRetrieved chunks ({len(chunks)}):")
        for i, chunk in enumerate(chunks, 1):
            preview = chunk.text[:120].replace("\n", " ")
            print(f"  [{i}] {chunk.source_path.name} p.{chunk.page_start}-{chunk.page_end}: {preview}…")

        print()
        for model in MODELS:
            short = model.split("/")[-1]
            try:
                result = call_model(client, model, qa["question"], chunks)
                print(f"── {short}  ({result.latency:.1f}s) ──")
                print(result.answer)
            except Exception as e:
                print(f"── {short}  ERROR: {e}")
            print()

    print(sep)
    print("REVIEW: check each answer for accuracy, citation, and correct response language.")
    print(sep)


if __name__ == "__main__":
    main()

"""
Benchmark embedding models for multilingual retrieval quality.

Models:
  paraphrase-multilingual-mpnet-base-v2  ~278 MB  768 dims  50+ languages
  multilingual-e5-small                  ~117 MB  384 dims  100 languages
  BAAI/bge-m3                            ~570 MB  1024 dims 100 languages

Metrics:
  Hit@1/3/5  ground-truth chunk in top-K by cosine similarity
  MRR        mean reciprocal rank of first correct hit
  Embed time seconds to embed all chunks per PDF
  Dims       vector size (affects ChromaDB index)

Ground truth: 6 validated Q&A pairs — correct chunk identified by fragment match.
Note: bge-m3 downloads ~570 MB on first run.
"""

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from src.core.base import ExtractionResult
from src.ingestion.chunker import RecursiveChunker
from src.ingestion.extraction import HybridExtractor

# ── Config ─────────────────────────────────────────────────────────────────────

BASE = Path(__file__).parent.parent / "data" / "manuals"

PDFS = {
    "nachi":      BASE / "robot/nachi/nachi_robot_maintenance_cfds_v3_en.pdf",
    "siemens":    BASE / "plc/siemens/siemens_plc_s71200_manual_es.pdf",
    "mindvision": BASE / "camara/mindvision/mindvision_camera_python_interface_en.pdf",
    "opcua":      BASE / "protocols/opcua/opcua_connection_guide_de.pdf",
}

MODELS = [
    {
        "name": "mpnet-multilingual",
        "model_id": "paraphrase-multilingual-mpnet-base-v2",
        "e5_prefix": False,
    },
    {
        "name": "e5-small-multilingual",
        "model_id": "intfloat/multilingual-e5-small",
        "e5_prefix": True,  # requires "query: " / "passage: " prefixes
    },
    {
        "name": "bge-m3",
        "model_id": "BAAI/bge-m3",
        "e5_prefix": False,
    },
]

# question → fragment that must appear in the correct chunk
QA_SET = [
    {
        "id": "nachi_q1",
        "doc": "nachi",
        "question": "What must be done while performing inspection and maintenance of a robot controller?",
        "fragment": "2 or more persons",
    },
    {
        "id": "siemens_q3",
        "doc": "siemens",
        "question": "¿Qué tipos de módulos E/S pueden extender el CPU S7-1200?",
        "fragment": "IO-Link",
    },
    {
        "id": "siemens_q4",
        "doc": "siemens",
        "question": "¿Cuál es la profundidad máxima de anidamiento de bloques de programa?",
        "fragment": "anidamiento",
    },
    {
        "id": "mindvision_q5",
        "doc": "mindvision",
        "question": "What must be done after calling stream_on() to acquire images with get_image?",
        "fragment": "stream_channel_num",
    },
    {
        "id": "opcua_q7",
        "doc": "opcua",
        "question": "Welchen Standard-Port verwendet der OPC UA Server des Nachi Controllers?",
        "fragment": "16664",
    },
    {
        "id": "opcua_q8",
        "doc": "opcua",
        "question": "Welche Variablentypen stellt die OPC UA Schnittstelle zur Verfügung?",
        "fragment": "V201",
    },
]

BATCH_SIZE = 32

# ── Data structures ────────────────────────────────────────────────────────────

@dataclass
class QueryResult:
    qa_id: str
    doc: str
    question: str
    fragment: str
    rank: int | None  # None = not found in any chunk


@dataclass
class ModelReport:
    name: str
    dims: int
    load_time_s: float
    embed_times: dict[str, float] = field(default_factory=dict)  # doc → seconds
    query_results: list[QueryResult] = field(default_factory=list)

    def hit_at_k(self, k: int) -> float:
        if not self.query_results:
            return 0.0
        hits = sum(1 for r in self.query_results if r.rank is not None and r.rank <= k)
        return hits / len(self.query_results)

    def mrr(self) -> float:
        if not self.query_results:
            return 0.0
        return sum(
            1 / r.rank for r in self.query_results if r.rank is not None
        ) / len(self.query_results)


# ── Encoding helpers ───────────────────────────────────────────────────────────

def encode_passages(
    model: SentenceTransformer, texts: list[str], e5_prefix: bool
) -> np.ndarray:
    if e5_prefix:
        texts = [f"passage: {t}" for t in texts]
    return model.encode(
        texts,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=False,
    )


def encode_query(
    model: SentenceTransformer, question: str, e5_prefix: bool
) -> np.ndarray:
    text = f"query: {question}" if e5_prefix else question
    return model.encode(text, normalize_embeddings=True)


# ── Retrieval ──────────────────────────────────────────────────────────────────

def retrieve_rank(
    query_vec: np.ndarray,
    passage_vecs: np.ndarray,
    chunk_texts: list[str],
    fragment: str,
) -> int | None:
    """Return 1-based rank of the first chunk containing fragment, or None."""
    scores = passage_vecs @ query_vec  # cosine sim (both normalized)
    ranked_indices = np.argsort(scores)[::-1]
    frag_lower = fragment.lower()
    for rank, idx in enumerate(ranked_indices, 1):
        if frag_lower in chunk_texts[idx].lower():
            return rank
    return None


# ── Main eval ─────────────────────────────────────────────────────────────────

def run_eval() -> list[ModelReport]:
    extractor = HybridExtractor()
    chunker = RecursiveChunker()

    print("Extracting and chunking all PDFs ...", flush=True)
    doc_chunks: dict[str, list[str]] = {}
    for doc, path in PDFS.items():
        if not path.exists():
            print(f"  [SKIP] {path.name}")
            continue
        result = extractor.extract(path)
        chunk_result = chunker.chunk(result)
        doc_chunks[doc] = [c.text for c in chunk_result.chunks]
        print(f"  {doc}: {len(doc_chunks[doc])} chunks", flush=True)

    reports: list[ModelReport] = []

    for model_cfg in MODELS:
        name = model_cfg["name"]
        model_id = model_cfg["model_id"]
        e5_prefix = model_cfg["e5_prefix"]

        print(f"\nLoading {name} ({model_id}) ...", flush=True)
        t0 = time.perf_counter()
        model = SentenceTransformer(model_id)
        load_time = time.perf_counter() - t0
        dims = model.get_sentence_embedding_dimension()
        print(f"  loaded in {load_time:.1f}s  dims={dims}", flush=True)

        report = ModelReport(name=name, dims=dims, load_time_s=load_time)

        # Embed all chunks per doc
        doc_vecs: dict[str, np.ndarray] = {}
        for doc, texts in doc_chunks.items():
            print(f"  embedding {doc} ({len(texts)} chunks) ...", flush=True)
            t1 = time.perf_counter()
            vecs = encode_passages(model, texts, e5_prefix)
            report.embed_times[doc] = time.perf_counter() - t1
            doc_vecs[doc] = vecs

        # Evaluate each Q&A pair
        for qa in QA_SET:
            doc = qa["doc"]
            if doc not in doc_chunks:
                continue
            q_vec = encode_query(model, qa["question"], e5_prefix)
            rank = retrieve_rank(q_vec, doc_vecs[doc], doc_chunks[doc], qa["fragment"])
            report.query_results.append(QueryResult(
                qa_id=qa["id"],
                doc=doc,
                question=qa["question"],
                fragment=qa["fragment"],
                rank=rank,
            ))

        reports.append(report)
        del model  # free memory before loading next model

    return reports


# ── Report ─────────────────────────────────────────────────────────────────────

def print_report(reports: list[ModelReport]) -> None:
    print(f"\n{'=' * 80}")
    print("RETRIEVAL QUALITY")
    print(f"{'=' * 80}")
    print(f"{'Model':<26} {'Dims':>5} {'Hit@1':>6} {'Hit@3':>6} {'Hit@5':>6} {'MRR':>6} {'Load(s)':>8}")
    print("-" * 80)
    for r in reports:
        print(
            f"{r.name:<26} {r.dims:>5}"
            f" {r.hit_at_k(1):>5.0%} {r.hit_at_k(3):>6.0%} {r.hit_at_k(5):>6.0%}"
            f" {r.mrr():>6.2f} {r.load_time_s:>8.1f}"
        )

    print(f"\n{'=' * 80}")
    print("EMBEDDING SPEED  (seconds per doc)")
    print(f"{'=' * 80}")
    docs = list(next(r.embed_times for r in reports if r.embed_times).keys())
    header = f"{'Model':<26}" + "".join(f"{d:>12}" for d in docs)
    print(header)
    print("-" * 80)
    for r in reports:
        row = f"{r.name:<26}" + "".join(f"{r.embed_times.get(d, 0):>11.2f}s" for d in docs)
        print(row)

    print(f"\n{'=' * 80}")
    print("PER-QUERY DETAIL")
    print(f"{'=' * 80}")
    for r in reports:
        print(f"\n[{r.name}]")
        print(f"  {'Q-id':<20} {'Doc':<12} {'Fragment':<22} {'Rank':>5}")
        print(f"  {'-'*62}")
        for qr in r.query_results:
            rank = str(qr.rank) if qr.rank else "—"
            print(f"  {qr.qa_id:<20} {qr.doc:<12} {qr.fragment:<22} {rank:>5}")


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    reports = run_eval()
    print_report(reports)

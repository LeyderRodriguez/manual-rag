"""
Benchmark three chunking strategies on extracted manual text.

Strategies:
  A — Fixed-size:             ~512 tokens (~2048 chars), 50-token overlap
  B — Recursive paragraph:    \\n\\n → \\n split, ~500 tokens target per chunk
  C — Structure-aware:        header detection + size-bounded sections + metadata

Input:  HybridExtractor.extract() → ExtractionResult (one per PDF)
Output: per-PDF table (chunk count, size distribution, boundary ratio, list fragmentation)
        + smoke test against 6 validated Q&A fragments
"""

import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from src.core.base import ExtractionResult
from src.ingestion.extraction import HybridExtractor

# ── Config ─────────────────────────────────────────────────────────────────────

CHARS_PER_TOKEN = 4

FIXED_SIZE    = 512 * CHARS_PER_TOKEN   # 2048 chars
FIXED_OVERLAP = 50  * CHARS_PER_TOKEN   # 200 chars
RECUR_SIZE    = 500 * CHARS_PER_TOKEN   # 2000 chars
STRUCT_MAX    = 800 * CHARS_PER_TOKEN   # 3200 chars

BASE = Path(__file__).parent.parent / "data" / "manuals"

PDFS = {
    "nachi":      BASE / "robot/nachi/nachi_robot_maintenance_cfds_v3_en.pdf",
    "siemens":    BASE / "plc/siemens/siemens_plc_s71200_manual_es.pdf",
    "mindvision": BASE / "camara/mindvision/mindvision_camera_python_interface_en.pdf",
    "opcua":      BASE / "protocols/opcua/opcua_connection_guide_de.pdf",
}

# Validated ground truth: answer fragment must appear in the extracted text.
# Q2 (nachi) and Q6 (mindvision) discarded — unverified.
QA_SET = [
    {"id": "nachi_q1",      "doc": "nachi",      "fragment": "2 or more persons"},
    {"id": "siemens_q3",    "doc": "siemens",    "fragment": "IO-Link"},
    {"id": "siemens_q4",    "doc": "siemens",    "fragment": "anidamiento"},
    {"id": "mindvision_q5", "doc": "mindvision", "fragment": "stream_channel_num"},
    {"id": "opcua_q7",      "doc": "opcua",      "fragment": "16664"},
    {"id": "opcua_q8",      "doc": "opcua",      "fragment": "V201"},
]

# ── Data structures ────────────────────────────────────────────────────────────

@dataclass
class Chunk:
    text: str
    page_start: int
    page_end: int
    metadata: dict = field(default_factory=dict)


# ── Strategy A — Fixed-size ────────────────────────────────────────────────────

def chunk_fixed(
    result: ExtractionResult,
    size: int = FIXED_SIZE,
    overlap: int = FIXED_OVERLAP,
) -> list[Chunk]:
    # Build flat text and a char-offset → page_number index
    offsets: list[tuple[int, int]] = []  # (char_start, page_number)
    flat = ""
    for page in result.pages:
        offsets.append((len(flat), page.page_number))
        flat += page.text

    def page_at(pos: int) -> int:
        for i in range(len(offsets) - 1, -1, -1):
            if pos >= offsets[i][0]:
                return offsets[i][1]
        return offsets[0][1]

    chunks: list[Chunk] = []
    pos = 0
    while pos < len(flat):
        end = min(pos + size, len(flat))
        chunks.append(Chunk(
            text=flat[pos:end],
            page_start=page_at(pos),
            page_end=page_at(end - 1),
        ))
        pos += size - overlap
    return chunks


# ── Strategy B — Recursive paragraph-aware ────────────────────────────────────

def chunk_recursive(
    result: ExtractionResult,
    max_size: int = RECUR_SIZE,
) -> list[Chunk]:
    chunks: list[Chunk] = []

    for page in result.pages:
        if not page.text.strip():
            continue
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", page.text) if p.strip()]
        current = ""

        for para in paragraphs:
            if len(current) + len(para) + 2 <= max_size:
                current = (current + "\n\n" + para).strip()
            else:
                if current:
                    chunks.append(Chunk(
                        text=current,
                        page_start=page.page_number,
                        page_end=page.page_number,
                    ))
                if len(para) > max_size:
                    lines = para.split("\n")
                    sub = ""
                    for line in lines:
                        if len(sub) + len(line) + 1 <= max_size:
                            sub = (sub + "\n" + line).strip()
                        else:
                            if sub:
                                chunks.append(Chunk(
                                    text=sub,
                                    page_start=page.page_number,
                                    page_end=page.page_number,
                                ))
                            sub = line
                    current = sub
                else:
                    current = para

        if current:
            chunks.append(Chunk(
                text=current,
                page_start=page.page_number,
                page_end=page.page_number,
            ))

    return chunks


# ── Strategy C — Structure-aware ──────────────────────────────────────────────

_HEADER_RE = re.compile(
    r"^(?:"
    r"\d+[\.\d]*\s+[A-ZÁÉÍÓÚÜÑ\w]"           # 1.2 Title / 1.2.3 Title
    r"|[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ\s\-]{5,}"     # ALL CAPS line (≥6 chars)
    r"|(?:CHAPTER|SECTION|APPENDIX|Kapitel|Abschnitt)\s"
    r")",
    re.IGNORECASE,
)


def _is_header(line: str) -> bool:
    return bool(_HEADER_RE.match(line.strip()))


def _split_by_size(
    text: str,
    max_size: int,
    page_start: int,
    page_end: int,
    metadata: dict,
) -> list[Chunk]:
    if len(text) <= max_size:
        return [Chunk(text=text, page_start=page_start, page_end=page_end, metadata=metadata)]

    chunks: list[Chunk] = []
    paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    current = ""
    for para in paras:
        if len(current) + len(para) + 2 <= max_size:
            current = (current + "\n\n" + para).strip()
        else:
            if current:
                chunks.append(Chunk(
                    text=current,
                    page_start=page_start,
                    page_end=page_end,
                    metadata=metadata,
                ))
            current = para
    if current:
        chunks.append(Chunk(
            text=current,
            page_start=page_start,
            page_end=page_end,
            metadata=metadata,
        ))
    return chunks


def chunk_structure(
    result: ExtractionResult,
    max_size: int = STRUCT_MAX,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    section_title = ""
    section_lines: list[str] = []
    section_page_start = result.pages[0].page_number if result.pages else 1
    section_page_end = section_page_start

    def flush() -> None:
        text = "\n".join(section_lines).strip()
        if text:
            chunks.extend(_split_by_size(
                text, max_size,
                section_page_start, section_page_end,
                {"section_title": section_title},
            ))

    for page in result.pages:
        if not page.text.strip():
            continue
        for line in page.text.split("\n"):
            if _is_header(line):
                flush()
                section_title = line.strip()
                section_lines = []
                section_page_start = page.page_number
            else:
                section_lines.append(line)
            section_page_end = page.page_number

    flush()
    return chunks


# ── Metrics ────────────────────────────────────────────────────────────────────

def boundary_ratio(chunks: list[Chunk]) -> float:
    """Fraction of chunks whose text starts at a natural boundary."""
    if not chunks:
        return 0.0
    at_boundary = sum(
        1 for c in chunks
        if c.text and (
            c.text[0].isupper()
            or re.match(r"^\d+[\.\d]*\s", c.text)
        )
    )
    return at_boundary / len(chunks)


def fragmented_lists(chunks: list[Chunk]) -> int:
    """Count adjacent chunk pairs where a numbered list is split across the boundary."""
    count = 0
    numbered = re.compile(r"\d+\.\s+\w")
    for i in range(len(chunks) - 1):
        tail = chunks[i].text[-80:]
        head = chunks[i + 1].text[:80]
        if numbered.search(tail) and numbered.search(head):
            count += 1
    return count


def smoke_test(chunks: list[Chunk], doc: str) -> list[dict]:
    results = []
    for qa in QA_SET:
        if qa["doc"] != doc:
            continue
        fragment = qa["fragment"].lower()
        hit_rank = next(
            (rank for rank, c in enumerate(chunks, 1) if fragment in c.text.lower()),
            None,
        )
        results.append({
            "id": qa["id"],
            "fragment": qa["fragment"],
            "found": hit_rank is not None,
            "rank": hit_rank,
        })
    return results


# ── Report ─────────────────────────────────────────────────────────────────────

STRATEGIES = ["A_fixed", "B_recursive", "C_structure"]


def print_report(all_reports: dict[str, dict[str, list[Chunk]]]) -> None:
    for doc, strats in all_reports.items():
        print(f"\n{'=' * 76}")
        print(f"DOC: {doc}")
        print(f"{'=' * 76}")
        print(f"{'Strategy':<14} {'Chunks':>6} {'Avg':>6} {'p50':>6} {'p90':>6} {'Max':>7} {'Boundary':>9} {'FragList':>9}")
        print("-" * 76)

        for strat in STRATEGIES:
            chunks = strats[strat]
            sizes = [len(c.text) for c in chunks]
            if not sizes:
                continue
            avg  = int(statistics.mean(sizes))
            p50  = int(statistics.median(sizes))
            p90  = int(sorted(sizes)[int(len(sizes) * 0.9)])
            mx   = max(sizes)
            br   = boundary_ratio(chunks)
            fl   = fragmented_lists(chunks)
            print(
                f"{strat:<14} {len(chunks):>6} {avg:>6} {p50:>6} {p90:>6} {mx:>7}"
                f" {br:>8.0%} {fl:>9}"
            )

    print(f"\n{'=' * 76}")
    print("SMOKE TEST  (fragment found = answer in at least one chunk; rank = position)")
    print(f"{'=' * 76}")

    for doc, strats in all_reports.items():
        print(f"\n--- {doc} ---")
        print(f"{'Strategy':<14} {'Q-id':<20} {'Fragment':<22} {'Found':>5} {'Rank':>5}")
        print("-" * 70)
        for strat in STRATEGIES:
            chunks = strats[strat]
            for r in smoke_test(chunks, doc):
                found = "YES" if r["found"] else "NO"
                rank  = str(r["rank"]) if r["rank"] else "-"
                print(f"{strat:<14} {r['id']:<20} {r['fragment']:<22} {found:>5} {rank:>5}")


# ── Main ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    extractor = HybridExtractor()
    all_reports: dict[str, dict[str, list[Chunk]]] = {}

    for doc, path in PDFS.items():
        if not path.exists():
            print(f"[SKIP] not found: {path}")
            continue
        print(f"\nProcessing {path.name} ...", flush=True)
        result = extractor.extract(path)

        print("  → A (fixed-size)", flush=True)
        a = chunk_fixed(result)
        print("  → B (recursive paragraph)", flush=True)
        b = chunk_recursive(result)
        print("  → C (structure-aware)", flush=True)
        c = chunk_structure(result)

        all_reports[doc] = {"A_fixed": a, "B_recursive": b, "C_structure": c}

    print_report(all_reports)

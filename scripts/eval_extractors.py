"""
Benchmark individual and hybrid PDF extractors across all manuals.

Extractors tested:
  - pdfplumber      (individual)
  - pypdf           (individual)
  - pymupdf         (individual)
  - pymupdf4llm     (individual, markdown output)
  - hybrid_a        pymupdf primary  → pdfplumber fallback (empty pages)
  - hybrid_b        pdfplumber primary (10s timeout) → pypdf fallback
"""

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # pymupdf
import pdfplumber
import pymupdf4llm
from pypdf import PdfReader

BASE = Path(__file__).parent.parent / "data" / "manuals"

PDFS = [
    BASE / "robot/nachi/nachi_robot_maintenance_cfds_v3_en.pdf",
    BASE / "plc/siemens/siemens_plc_s71200_manual_es.pdf",
    BASE / "camara/mindvision/mindvision_camera_python_interface_en.pdf",
    BASE / "protocols/opcua/opcua_connection_guide_de.pdf",
]

PAGE_TIMEOUT = 10  # seconds, for pdfplumber per-page timeout


@dataclass
class PageResult:
    page: int
    chars: int
    extractor_used: str
    elapsed_ms: float
    fallback_triggered: bool = False


@dataclass
class ExtractorReport:
    name: str
    pdf: str
    total_pages: int
    extracted_pages: int
    total_chars: int
    elapsed_s: float
    fallbacks: int = 0
    sample: str = ""
    pages: list[PageResult] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Individual extractors
# ---------------------------------------------------------------------------

def run_pymupdf(path: Path) -> ExtractorReport:
    t0 = time.perf_counter()
    doc = fitz.open(str(path))
    total = len(doc)
    pages = []
    for i, page in enumerate(doc, 1):
        tp = time.perf_counter()
        text = page.get_text()
        pages.append(PageResult(
            page=i,
            chars=len(text),
            extractor_used="pymupdf",
            elapsed_ms=(time.perf_counter() - tp) * 1000,
        ))
    doc.close()
    all_text = "".join(p.chars * " " for p in pages)  # placeholder for sample
    # redo for sample (read text from first non-empty page)
    sample = _pymupdf_sample(path)
    return ExtractorReport(
        name="pymupdf",
        pdf=path.name,
        total_pages=total,
        extracted_pages=sum(1 for p in pages if p.chars > 50),
        total_chars=sum(p.chars for p in pages),
        elapsed_s=time.perf_counter() - t0,
        sample=sample,
        pages=pages,
    )


def _pymupdf_sample(path: Path) -> str:
    doc = fitz.open(str(path))
    for page in doc:
        text = page.get_text().strip()
        if len(text) > 100:
            doc.close()
            return text[:400]
    doc.close()
    return ""


def run_pdfplumber(path: Path) -> ExtractorReport:
    t0 = time.perf_counter()
    pages = []
    sample = ""
    with pdfplumber.open(str(path)) as pdf:
        total = len(pdf.pages)
        for i, page in enumerate(pdf.pages, 1):
            tp = time.perf_counter()
            text = page.extract_text() or ""
            elapsed = (time.perf_counter() - tp) * 1000
            pages.append(PageResult(page=i, chars=len(text), extractor_used="pdfplumber", elapsed_ms=elapsed))
            if not sample and len(text) > 100:
                sample = text[:400]
    return ExtractorReport(
        name="pdfplumber",
        pdf=path.name,
        total_pages=total,
        extracted_pages=sum(1 for p in pages if p.chars > 50),
        total_chars=sum(p.chars for p in pages),
        elapsed_s=time.perf_counter() - t0,
        sample=sample,
        pages=pages,
    )


def run_pypdf(path: Path) -> ExtractorReport:
    t0 = time.perf_counter()
    pages = []
    sample = ""
    reader = PdfReader(str(path))
    total = len(reader.pages)
    for i, page in enumerate(reader.pages, 1):
        tp = time.perf_counter()
        text = page.extract_text() or ""
        elapsed = (time.perf_counter() - tp) * 1000
        pages.append(PageResult(page=i, chars=len(text), extractor_used="pypdf", elapsed_ms=elapsed))
        if not sample and len(text) > 100:
            sample = text[:400]
    return ExtractorReport(
        name="pypdf",
        pdf=path.name,
        total_pages=total,
        extracted_pages=sum(1 for p in pages if p.chars > 50),
        total_chars=sum(p.chars for p in pages),
        elapsed_s=time.perf_counter() - t0,
        sample=sample,
        pages=pages,
    )


# ---------------------------------------------------------------------------
# pymupdf4llm: markdown output, page chunks
# ---------------------------------------------------------------------------

def run_pymupdf4llm(path: Path) -> ExtractorReport:
    t0 = time.perf_counter()
    chunks = pymupdf4llm.to_markdown(str(path), page_chunks=True)
    elapsed = time.perf_counter() - t0

    pages = []
    sample = ""
    for chunk in chunks:
        text = chunk.get("text", "")
        page_num = chunk.get("metadata", {}).get("page", 0) + 1
        pages.append(PageResult(
            page=page_num,
            chars=len(text),
            extractor_used="pymupdf4llm",
            elapsed_ms=0.0,
        ))
        if not sample and len(text.strip()) > 100:
            sample = text.strip()[:400]

    return ExtractorReport(
        name="pymupdf4llm",
        pdf=path.name,
        total_pages=len(chunks),
        extracted_pages=sum(1 for p in pages if p.chars > 50),
        total_chars=sum(p.chars for p in pages),
        elapsed_s=elapsed,
        sample=sample,
        pages=pages,
    )


# ---------------------------------------------------------------------------
# Hybrid A: pymupdf primary → pdfplumber fallback on empty pages
# ---------------------------------------------------------------------------

def run_hybrid_a(path: Path) -> ExtractorReport:
    t0 = time.perf_counter()
    doc = fitz.open(str(path))
    total = len(doc)
    pages_raw = [(i + 1, doc[i].get_text()) for i in range(total)]
    doc.close()

    results = []
    fallbacks = 0
    sample = ""

    with pdfplumber.open(str(path)) as pdf:
        for page_num, text in pages_raw:
            tp = time.perf_counter()
            used = "pymupdf"
            triggered = False
            if len(text.strip()) < 50:
                text = pdf.pages[page_num - 1].extract_text() or ""
                used = "pdfplumber"
                triggered = True
                fallbacks += 1
            results.append(PageResult(
                page=page_num,
                chars=len(text),
                extractor_used=used,
                elapsed_ms=(time.perf_counter() - tp) * 1000,
                fallback_triggered=triggered,
            ))
            if not sample and len(text) > 100:
                sample = text[:400]

    return ExtractorReport(
        name="hybrid_a (pymupdf→pdfplumber)",
        pdf=path.name,
        total_pages=total,
        extracted_pages=sum(1 for r in results if r.chars > 50),
        total_chars=sum(r.chars for r in results),
        elapsed_s=time.perf_counter() - t0,
        fallbacks=fallbacks,
        sample=sample,
        pages=results,
    )


# ---------------------------------------------------------------------------
# Hybrid B: pdfplumber primary (10s timeout) → pypdf fallback
# ---------------------------------------------------------------------------

def _extract_page_pdfplumber(pdf_path: str, page_index: int) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        return pdf.pages[page_index].extract_text() or ""


def run_hybrid_b(path: Path) -> ExtractorReport:
    t0 = time.perf_counter()
    reader = PdfReader(str(path))
    total = len(reader.pages)
    results = []
    fallbacks = 0
    sample = ""

    for i in range(total):
        tp = time.perf_counter()
        triggered = False
        text = ""
        used = "pdfplumber"
        try:
            with ThreadPoolExecutor(max_workers=1) as ex:
                future = ex.submit(_extract_page_pdfplumber, str(path), i)
                text = future.result(timeout=PAGE_TIMEOUT)
        except FuturesTimeout:
            text = reader.pages[i].extract_text() or ""
            used = "pypdf"
            triggered = True
            fallbacks += 1
        except Exception:
            text = reader.pages[i].extract_text() or ""
            used = "pypdf"
            triggered = True
            fallbacks += 1

        results.append(PageResult(
            page=i + 1,
            chars=len(text),
            extractor_used=used,
            elapsed_ms=(time.perf_counter() - tp) * 1000,
            fallback_triggered=triggered,
        ))
        if not sample and len(text) > 100:
            sample = text[:400]

    return ExtractorReport(
        name="hybrid_b (pdfplumber→pypdf)",
        pdf=path.name,
        total_pages=total,
        extracted_pages=sum(1 for r in results if r.chars > 50),
        total_chars=sum(r.chars for r in results),
        elapsed_s=time.perf_counter() - t0,
        fallbacks=fallbacks,
        sample=sample,
        pages=results,
    )


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def print_report(reports: list[ExtractorReport]) -> None:
    pdf_names = sorted({r.pdf for r in reports})

    for pdf in pdf_names:
        pdf_reports = [r for r in reports if r.pdf == pdf]
        print(f"\n{'=' * 70}")
        print(f"PDF: {pdf}")
        print(f"{'=' * 70}")
        print(f"{'Extractor':<32} {'Pages OK':>8} {'Chars':>10} {'Time(s)':>8} {'Fallbacks':>10}")
        print("-" * 70)
        for r in pdf_reports:
            print(
                f"{r.name:<32} {r.extracted_pages:>5}/{r.total_pages:<3}"
                f"{r.total_chars:>10,} {r.elapsed_s:>8.2f} {r.fallbacks:>10}"
            )

    print(f"\n{'=' * 70}")
    print("SAMPLE TEXT COMPARISON (first non-empty page, first 400 chars)")
    print(f"{'=' * 70}")
    for pdf in pdf_names:
        pdf_reports = [r for r in reports if r.pdf == pdf]
        print(f"\n--- {pdf} ---")
        for r in pdf_reports:
            print(f"\n[{r.name}]")
            print(r.sample or "(empty)")
            print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

RUNNERS = [
    ("pymupdf",                       run_pymupdf),
    ("pdfplumber",                    run_pdfplumber),
    ("pypdf",                         run_pypdf),
    ("pymupdf4llm",                   run_pymupdf4llm),
    ("hybrid_a (pymupdf→pdfplumber)", run_hybrid_a),
    ("hybrid_b (pdfplumber→pypdf)",   run_hybrid_b),
]

if __name__ == "__main__":
    all_reports: list[ExtractorReport] = []

    for path in PDFS:
        if not path.exists():
            print(f"[SKIP] not found: {path}")
            continue
        print(f"\nProcessing {path.name} ...", flush=True)
        for label, runner in RUNNERS:
            print(f"  → {label}", flush=True)
            try:
                report = runner(path)
                all_reports.append(report)
            except Exception as e:
                print(f"     ERROR: {e}")

    print_report(all_reports)

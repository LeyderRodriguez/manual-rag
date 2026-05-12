"""Validate PyMuPDFReader extraction quality across all indexed PDFs.

Decision: PyMuPDFReader (llama-index-readers-file) confirmed as extractor.
See docs/decisions/extraction_stack.md for benchmark history.

Criteria:
  - Coverage:  % of pages with non-empty extracted text
  - Volume:    total characters extracted per document
  - Quality:   artifact indicator (replacement chars U+FFFD)
  - Speed:     extraction time per document

Usage:
    PYTHONPATH=. uv run python scripts/eval_extractors.py
    PYTHONPATH=. uv run python scripts/eval_extractors.py --sample
"""

import argparse
import glob
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DocResult:
    name: str
    total_pages: int
    pages_with_text: int
    total_chars: int
    elapsed: float
    sample_text: str

    @property
    def coverage(self) -> float:
        return self.pages_with_text / self.total_pages if self.total_pages else 0.0

    @property
    def avg_chars(self) -> float:
        return self.total_chars / self.pages_with_text if self.pages_with_text else 0.0

    @property
    def artifact_ratio(self) -> float:
        return self.sample_text.count("�") / max(len(self.sample_text), 1)


def run_pymupdf(pdf_path: Path) -> DocResult:
    from llama_index.core import SimpleDirectoryReader
    from llama_index.readers.file import PyMuPDFReader
    t0 = time.perf_counter()
    docs = SimpleDirectoryReader(
        input_files=[str(pdf_path)],
        file_extractor={".pdf": PyMuPDFReader()},
    ).load_data()
    elapsed = time.perf_counter() - t0

    pages_with_text = sum(1 for d in docs if d.text.strip())
    total_chars = sum(len(d.text) for d in docs)
    sample = next((d.text[:200] for d in docs if d.text.strip()), "")

    return DocResult(
        name=pdf_path.stem,
        total_pages=len(docs),
        pages_with_text=pages_with_text,
        total_chars=total_chars,
        elapsed=elapsed,
        sample_text=sample,
    )


def print_table(results: list[DocResult], show_sample: bool) -> None:
    sep = "=" * 85
    print(f"\n{sep}")
    print("  PyMuPDFReader — extraction quality")
    print(sep)

    header = f"{'Document':<48} {'Pages':>6} {'Covered':>8} {'Chars':>10} {'Avg/p':>7} {'Time':>6}"
    print(header)
    print("-" * len(header))

    for r in results:
        print(
            f"{r.name[:47]:<48} {r.total_pages:>6} "
            f"{r.coverage:>7.0%} {r.total_chars:>10,} "
            f"{r.avg_chars:>7.0f} {r.elapsed:>5.1f}s"
        )

    print("-" * len(header))
    print(
        f"{'TOTAL / AVG':<48} {'':>6} "
        f"{sum(r.coverage for r in results)/len(results):>7.0%} "
        f"{sum(r.total_chars for r in results):>10,} {'':>7} "
        f"{sum(r.elapsed for r in results):>5.1f}s"
    )

    if show_sample:
        print("\n--- Text samples (first 200 chars, page 1) ---")
        for r in results:
            print(f"\n[{r.name[:50]}]")
            print(f"  {r.sample_text[:200].replace(chr(10), ' ')}")
            if r.artifact_ratio > 0:
                print(f"  WARNING artifact ratio: {r.artifact_ratio:.2%}")

    print(sep)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true", help="Show text sample per document")
    args = parser.parse_args()

    pdfs = sorted(glob.glob("data/manuals/**/*.pdf", recursive=True))
    if not pdfs:
        print("No PDFs found in data/manuals/. Run from the project root.")
        return

    pdf_paths = [Path(p) for p in pdfs]
    print(f"Found {len(pdf_paths)} PDFs")

    results = [run_pymupdf(p) for p in pdf_paths]
    print_table(results, args.sample)


if __name__ == "__main__":
    main()

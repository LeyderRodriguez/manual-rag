from pathlib import Path

import fitz  # pymupdf
import pdfplumber

from src.core.base import BaseExtractor, ExtractionResult, PageContent

EMPTY_PAGE_THRESHOLD = 50


class HybridExtractor(BaseExtractor):
    """pymupdf primary — pdfplumber fallback on empty pages."""

    def __init__(self, empty_threshold: int = EMPTY_PAGE_THRESHOLD) -> None:
        self.empty_threshold = empty_threshold

    def extract(self, pdf_path: Path) -> ExtractionResult:
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        raw_pages = self._extract_pymupdf(pdf_path)
        pages = self._apply_fallback(pdf_path, raw_pages)

        return ExtractionResult(
            source_path=pdf_path,
            total_pages=len(pages),
            pages=pages,
        )

    def _extract_pymupdf(self, pdf_path: Path) -> list[tuple[int, str]]:
        doc = fitz.open(str(pdf_path))
        try:
            return [(i + 1, page.get_text()) for i, page in enumerate(doc)]
        finally:
            doc.close()

    def _apply_fallback(
        self, pdf_path: Path, raw_pages: list[tuple[int, str]]
    ) -> list[PageContent]:
        empty_indices = [
            i for i, (_, text) in enumerate(raw_pages)
            if len(text.strip()) < self.empty_threshold
        ]

        if not empty_indices:
            return [
                PageContent(page_number=num, text=text, extractor_used="pymupdf")
                for num, text in raw_pages
            ]

        fallback_texts = self._extract_pdfplumber(pdf_path, empty_indices)

        pages = []
        for i, (num, text) in enumerate(raw_pages):
            if i in empty_indices:
                fallback_text = fallback_texts.get(i, "")
                pages.append(PageContent(
                    page_number=num,
                    text=fallback_text,
                    extractor_used="pdfplumber",
                    fallback_triggered=True,
                ))
            else:
                pages.append(PageContent(
                    page_number=num,
                    text=text,
                    extractor_used="pymupdf",
                ))
        return pages

    def _extract_pdfplumber(
        self, pdf_path: Path, indices: list[int]
    ) -> dict[int, str]:
        results: dict[int, str] = {}
        with pdfplumber.open(str(pdf_path)) as pdf:
            for i in indices:
                if i < len(pdf.pages):
                    results[i] = pdf.pages[i].extract_text() or ""
        return results

import re
from pathlib import Path

from src.core.base import BaseChunker, Chunk, ChunkResult, ExtractionResult

DEFAULT_MAX_CHARS = 2000
DEFAULT_MIN_CHARS = 50


class RecursiveChunker(BaseChunker):
    """Paragraph-aware chunker: splits on \\n\\n → \\n, bounded by max_chars."""

    def __init__(
        self,
        max_chars: int = DEFAULT_MAX_CHARS,
        min_chars: int = DEFAULT_MIN_CHARS,
    ) -> None:
        self.max_chars = max_chars
        self.min_chars = min_chars

    def chunk(self, result: ExtractionResult) -> ChunkResult:
        raw_chunks = self._split_pages(result)
        merged = self._merge_short(raw_chunks)
        chunks = [
            Chunk(
                text=text,
                page_start=page,
                page_end=page,
                source_path=result.source_path,
                chunk_index=i,
            )
            for i, (text, page) in enumerate(merged)
        ]
        return ChunkResult(
            source_path=result.source_path,
            total_chunks=len(chunks),
            chunks=chunks,
        )

    def _split_pages(self, result: ExtractionResult) -> list[tuple[str, int]]:
        segments: list[tuple[str, int]] = []
        for page in result.pages:
            if not page.text.strip():
                continue
            paragraphs = [p.strip() for p in re.split(r"\n{2,}", page.text) if p.strip()]
            current = ""
            for para in paragraphs:
                if len(current) + len(para) + 2 <= self.max_chars:
                    current = (current + "\n\n" + para).strip()
                else:
                    if current:
                        segments.append((current, page.page_number))
                    if len(para) > self.max_chars:
                        segments.extend(self._split_long(para, page.page_number))
                        current = ""
                    else:
                        current = para
            if current:
                segments.append((current, page.page_number))
        return segments

    def _split_long(self, text: str, page: int) -> list[tuple[str, int]]:
        segments: list[tuple[str, int]] = []
        lines = text.split("\n")
        current = ""
        for line in lines:
            if len(current) + len(line) + 1 <= self.max_chars:
                current = (current + "\n" + line).strip()
            else:
                if current:
                    segments.append((current, page))
                current = line
        if current:
            segments.append((current, page))
        return segments

    def _merge_short(
        self, segments: list[tuple[str, int]]
    ) -> list[tuple[str, int]]:
        """Merge consecutive short segments that together fit within max_chars."""
        if not segments:
            return []
        merged: list[tuple[str, int]] = []
        current_text, current_page = segments[0]
        for text, page in segments[1:]:
            combined = current_text + "\n\n" + text
            if len(current_text) < self.min_chars and len(combined) <= self.max_chars:
                current_text = combined.strip()
            else:
                merged.append((current_text, current_page))
                current_text, current_page = text, page
        merged.append((current_text, current_page))
        return merged

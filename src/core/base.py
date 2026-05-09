from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class PageContent:
    page_number: int
    text: str
    extractor_used: str
    fallback_triggered: bool = False


@dataclass
class ExtractionResult:
    source_path: Path
    total_pages: int
    pages: list[PageContent] = field(default_factory=list)

    @property
    def extracted_pages(self) -> int:
        return sum(1 for p in self.pages if p.text.strip())

    @property
    def full_text(self) -> str:
        return "\n".join(p.text for p in self.pages)


class BaseExtractor(ABC):
    @abstractmethod
    def extract(self, pdf_path: Path) -> ExtractionResult:
        raise NotImplementedError


@dataclass
class Chunk:
    text: str
    page_start: int
    page_end: int
    source_path: Path
    chunk_index: int
    metadata: dict = field(default_factory=dict)

    @property
    def char_count(self) -> int:
        return len(self.text)


@dataclass
class ChunkResult:
    source_path: Path
    total_chunks: int
    chunks: list[Chunk] = field(default_factory=list)


class BaseChunker(ABC):
    @abstractmethod
    def chunk(self, result: ExtractionResult) -> ChunkResult:
        raise NotImplementedError


@dataclass
class EmbeddedChunk:
    chunk: Chunk
    vector: list[float]


@dataclass
class EmbeddingResult:
    source_path: Path
    model_name: str
    embedded_chunks: list[EmbeddedChunk] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.embedded_chunks)


class BaseEmbedder(ABC):
    @abstractmethod
    def embed(self, chunk_result: ChunkResult) -> EmbeddingResult:
        raise NotImplementedError

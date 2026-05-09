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

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        raise NotImplementedError


@dataclass
class LLMResponse:
    answer: str
    sources: list[str]
    model: str


class BaseLLM(ABC):
    @abstractmethod
    def generate(self, question: str, chunks: list[Chunk]) -> LLMResponse:
        raise NotImplementedError


class BaseVectorStore(ABC):
    @abstractmethod
    def add(self, result: EmbeddingResult) -> int:
        """Upsert embedded chunks. Returns number of chunks stored."""
        raise NotImplementedError

    @abstractmethod
    def query(self, vector: list[float], k: int) -> list[Chunk]:
        """Return top-k chunks by cosine similarity."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, source_id: str) -> None:
        """Remove all chunks for a given source document."""
        raise NotImplementedError

    @abstractmethod
    def count(self, source_id: str) -> int:
        """Return number of stored chunks for source_id. 0 if not indexed."""
        raise NotImplementedError

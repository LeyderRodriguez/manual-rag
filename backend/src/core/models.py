"""Domain models — pure Python, no framework dependencies."""

from dataclasses import dataclass, field


@dataclass
class Source:
    doc_id: str
    page: str
    score: float
    text: str


@dataclass
class Answer:
    text: str
    sources: list[Source] = field(default_factory=list)


@dataclass
class IngestResult:
    document_count: int
    chunk_counts: dict[str, int] = field(default_factory=dict)

    @property
    def total_chunks(self) -> int:
        return sum(self.chunk_counts.values())


@dataclass
class ManualEntry:
    id: str
    file: str
    path: str
    manufacturer: str
    equipment_type: str
    language: str
    description: str
    title: str = ""


@dataclass
class InferredMetadata:
    manufacturer: str
    equipment_type: str
    language: str
    title: str
    description: str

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

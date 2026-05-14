"""ManualService — orchestration for the add-manual flow.

Two public methods:
  extract_metadata(pdf_path)  → InferredMetadata  (LLM call only, no side effects)
  confirm_add(pdf_path, metadata)  → IngestResult  (file copy + catalog + pipeline)

Neither method calls input() or displays UI — that's the adapter's job.
"""

import logging
import shutil
from pathlib import Path

from src.core.models import InferredMetadata, IngestResult, ManualEntry
from src.infrastructure.llm.inference import extract_text_from_pdf, infer_metadata
from src.infrastructure.storage.catalog import CatalogRepository

logger = logging.getLogger(__name__)

MANUALS_BASE = Path("data/manuals")


class ManualService:
    def __init__(
        self,
        catalog_repo: CatalogRepository,
        storage_path: Path,
        manuals_base: Path = MANUALS_BASE,
    ) -> None:
        self._catalog = catalog_repo
        self._storage_path = storage_path
        self._manuals_base = manuals_base

    def extract_metadata(self, pdf_path: Path) -> InferredMetadata | None:
        """LLM inference — no side effects, no user I/O."""
        text = extract_text_from_pdf(str(pdf_path))
        if not text.strip():
            return None

        result = infer_metadata(pdf_path.name, text)
        if result is None:
            return None

        return InferredMetadata(
            manufacturer=result["manufacturer"].strip().lower(),
            equipment_type=result["equipment_type"].strip().lower(),
            language=result["language"].strip().lower(),
            title=result["title"].strip(),
            description=result.get("description", "").strip(),
        )

    def delete_document(self, doc_id: str) -> IngestResult:
        """Remove a document from catalog, delete its PDF, and remove its chunks from Qdrant."""
        entry = self._catalog.find_by_id(doc_id)
        if entry is None:
            raise ValueError(f"Document '{doc_id}' not found in catalog.")

        from src.infrastructure.ingestion.pipeline import delete_from_store

        status = delete_from_store(
            doc_id=doc_id,
            storage_path=self._storage_path,
        )

        self._catalog.remove_entry(doc_id)

        pdf_path = self._manuals_base / entry.path
        if pdf_path.exists():
            pdf_path.unlink()
            self._cleanup_empty_parents(pdf_path)

        remaining_docs = self._catalog.load()
        return IngestResult(
            document_count=len(remaining_docs),
            chunk_counts={"_total": status["remaining_total"]},
        )

    def _cleanup_empty_parents(self, file_path: Path) -> None:
        """Remove empty ancestor directories up to (but not including) manuals_base."""
        parent = file_path.parent
        while parent != self._manuals_base and parent.exists():
            try:
                if not any(parent.iterdir()):
                    parent.rmdir()
                    parent = parent.parent
                else:
                    break
            except OSError as e:
                logger.warning("Failed to clean up parent dir %s: %s", parent, e)
                break

    def confirm_add(
        self,
        pdf_path: Path,
        metadata: InferredMetadata,
    ) -> IngestResult:
        """Copy PDF → write catalog entry → run ingestion. No user I/O."""
        target_rel = str(
            Path(metadata.equipment_type) / metadata.manufacturer / pdf_path.name
        )
        existing_paths = {e.path for e in self._catalog.load()}
        if target_rel in existing_paths:
            raise ValueError(
                f"'{target_rel}' already exists in the catalog. "
                "Remove the existing entry first or rename the source file."
            )

        target_dir = self._manuals_base / metadata.equipment_type / metadata.manufacturer
        target_dir.mkdir(parents=True, exist_ok=True)

        # Generate target filename: keep original stem, add extension
        target_path = target_dir / pdf_path.name

        # Handle name collisions by appending a suffix
        if target_path.exists():
            stem = target_path.stem
            suffix = 1
            while target_path.exists():
                target_path = target_dir / f"{stem}_{suffix}{target_path.suffix}"
                suffix += 1

        shutil.copy2(str(pdf_path), str(target_path))

        # Generate id — resolve collisions the same way as filename collisions
        stem = pdf_path.stem.lower().replace(" ", "_").replace("-", "_")
        base_id = f"{metadata.manufacturer}_{metadata.equipment_type}_{stem}"
        doc_id = base_id
        counter = 1
        while self._catalog.find_by_id(doc_id) is not None:
            doc_id = f"{base_id}_{counter}"
            counter += 1

        entry = ManualEntry(
            id=doc_id,
            title=metadata.title,
            file=target_path.name,
            path=str(target_path.relative_to(self._manuals_base)),
            manufacturer=metadata.manufacturer,
            equipment_type=metadata.equipment_type,
            language=metadata.language,
            description=metadata.description,
        )

        from src.infrastructure.ingestion.pipeline import ingest_single

        try:
            chunk_counts = ingest_single(
                pdf_path=target_path,
                metadata={
                    "id": entry.id,
                    "manufacturer": entry.manufacturer,
                    "equipment_type": entry.equipment_type,
                    "language": entry.language,
                },
                storage_path=self._storage_path,
            )
        except Exception:
            target_path.unlink(missing_ok=True)
            raise

        try:
            self._catalog.add_entry(entry)
        except Exception:
            from src.infrastructure.ingestion.pipeline import delete_from_store

            delete_from_store(
                doc_id=entry.id,
                storage_path=self._storage_path,
            )
            target_path.unlink(missing_ok=True)
            raise

        return IngestResult(
            document_count=1,
            chunk_counts=chunk_counts,
        )

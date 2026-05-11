"""CLI adapter — interactive loop, one-shot query, add-manual, ingest.

The only imports from the application are RAGService, ManualService, and core models.
No LlamaIndex, no ChromaDB, no infrastructure details here.
"""

import sys
from pathlib import Path

from src.core.models import Answer
from src.infrastructure.storage.catalog import CatalogRepository
from src.services.manual_service import ManualService
from src.services.rag_service import RAGService


def _load_manufacturers() -> list[dict]:
    """Return sorted list of {manufacturer, equipment_types, count} from catalog."""
    catalog = CatalogRepository().load()
    seen: dict[str, dict] = {}
    for entry in catalog:
        mfr = entry.manufacturer
        if mfr not in seen:
            seen[mfr] = {"manufacturer": mfr, "equipment_types": set(), "count": 0}
        seen[mfr]["equipment_types"].add(entry.equipment_type)
        seen[mfr]["count"] += 1
    return list(seen.values())


def _select_manufacturer() -> str | None:
    """Show manufacturer selector. Returns selected manufacturer or None for all."""
    manufacturers = _load_manufacturers()

    print("\n¿Sobre qué equipo quieres consultar?")
    for i, mfr in enumerate(manufacturers, 1):
        equipment = ", ".join(sorted(mfr["equipment_types"]))
        count = mfr["count"]
        label = f"{mfr['manufacturer'].capitalize():<14} — {equipment:<8} · {count} {'manual' if count == 1 else 'manuales'}"
        print(f"  [{i}] {label}")
    print("  [0] Todos los documentos (default)")

    while True:
        try:
            choice = input("\n> ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye.")
            sys.exit(0)
        if choice in ("0", ""):
            return None
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(manufacturers):
                return manufacturers[idx]["manufacturer"]
        except ValueError:
            pass
        print(f"  Opción inválida. Elige entre 0 y {len(manufacturers)}.")


def _print_answer(answer: Answer) -> None:
    print(f"\n{answer.text}\n")
    if answer.sources:
        print("Sources:")
        for s in answer.sources:
            print(f"  [{s.doc_id}, p.{s.page}]")
    print()


def _scope_label(manufacturer: str | None) -> str:
    return manufacturer.capitalize() if manufacturer else "Todos"


def run_interactive(
    service: RAGService,
    k: int,
    manufacturer: str | None = None,
) -> None:
    current = manufacturer if manufacturer is not None else _select_manufacturer()

    print(f"\nConsultando: {_scope_label(current)}")
    print("\nEscribe tu pregunta, /equipo para cambiar, o 'exit' / Ctrl+C para salir.")
    print(f"Recuperando top-{k} chunks por query.")
    print("=" * 60)

    while True:
        prompt = f"\n[{_scope_label(current)}] > "
        try:
            question = input(prompt).strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye.")
            sys.exit(0)

        if not question:
            continue
        if question.lower() in {"exit", "quit", "salir", "q"}:
            print("Bye.")
            sys.exit(0)
        if question.lower() == "/equipo":
            current = _select_manufacturer()
            continue

        answer = service.query(question, manufacturer=current)
        if not answer.sources:
            print("No se encontraron chunks relevantes. Verifica que el vectorstore esté poblado.\n")
            continue
        _print_answer(answer)


def run_once(
    service: RAGService,
    question: str,
    manufacturer: str | None = None,
) -> None:
    answer = service.query(question, manufacturer=manufacturer)
    if not answer.sources:
        print("No se encontraron chunks relevantes. Verifica que el vectorstore esté poblado.")
        return
    _print_answer(answer)


def run_ingest(service: RAGService, reset: bool = False) -> None:
    """Re-index all PDFs from the catalog into ChromaDB."""
    print("Starting ingestion...\n")
    result = service.ingest(reset=reset)
    print(f"\nDone. {result.document_count} documents indexed.")
    print(f"Total chunks: {result.total_chunks}")


def run_add_manual(service: RAGService, pdf_path: str) -> None:
    """Interactive flow: infer metadata → confirm → copy → index."""
    manual_svc = ManualService(
        catalog_repo=service.catalog,
        storage_path=service.storage_path,
    )

    path = Path(pdf_path)
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    print("\nExtracting metadata from PDF...")
    metadata = manual_svc.extract_metadata(path)
    if metadata is None:
        print("Could not extract metadata from this PDF.")
        sys.exit(1)

    print("\nInferred metadata:")
    print(f"  manufacturer:    {metadata.manufacturer}")
    print(f"  equipment_type:  {metadata.equipment_type}")
    print(f"  language:        {metadata.language}")
    print(f"  title:           {metadata.title}")
    print(f"  description:     {metadata.description}")

    print("\nCorrect? [Y/n] ")
    try:
        choice = input("> ").strip().lower()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        sys.exit(0)

    if choice in ("n", "no"):
        print("\nEnter corrections (empty = keep value):")
        try:
            mfr = input(f"  manufacturer [{metadata.manufacturer}]: ").strip()
            if mfr:
                metadata.manufacturer = mfr
            etype = input(f"  equipment_type [{metadata.equipment_type}]: ").strip()
            if etype:
                metadata.equipment_type = etype
            lang = input(f"  language [{metadata.language}]: ").strip()
            if lang:
                metadata.language = lang
            title = input(f"  title [{metadata.title}]: ").strip()
            if title:
                metadata.title = title
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            sys.exit(0)

    print("\nCopying PDF and indexing...")
    try:
        result = manual_svc.confirm_add(path, metadata)
    except Exception as e:
        print(f"Error during ingestion: {e}")
        sys.exit(1)

    print(f"\nDone. {result.document_count} documents in catalog.")
    print(f"Total chunks: {result.total_chunks}")

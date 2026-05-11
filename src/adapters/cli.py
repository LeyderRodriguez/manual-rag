"""CLI adapter — interactive loop and one-shot query.

The only imports from the application are RAGService and core models.
No LlamaIndex, no ChromaDB, no infrastructure details here.

Manufacturer selection is session state owned by this adapter.
It is passed per-call to service.query() — the service remains stateless.
"""

import json
import sys
from pathlib import Path

from src.core.models import Answer
from src.services.rag_service import RAGService

_CATALOG_PATH = Path("data/_metadata/index.json")


def _load_manufacturers() -> list[dict]:
    """Return sorted list of {manufacturer, equipment_types, count} from catalog."""
    catalog = json.loads(_CATALOG_PATH.read_text())["manuals"]
    seen: dict[str, dict] = {}
    for entry in catalog:
        mfr = entry["manufacturer"]
        if mfr not in seen:
            seen[mfr] = {"manufacturer": mfr, "equipment_types": set(), "count": 0}
        seen[mfr]["equipment_types"].add(entry["equipment_type"])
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
    print(f"  [0] Todos los documentos (default)")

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

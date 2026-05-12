"""CatalogRepository — single source of truth for data/_metadata/index.json.

Replaces three scattered hardcoded paths (cli.py, rag_service.py, pipeline.py).
All catalog reads and writes go through this class.
"""

import json
from datetime import date
from pathlib import Path

from src.core.models import ManualEntry

DEFAULT_CATALOG_PATH = Path("data/_metadata/index.json")

REQUIRED_FIELDS = {"id", "file", "path", "manufacturer", "equipment_type", "language"}


class CatalogRepository:
    def __init__(self, path: Path = DEFAULT_CATALOG_PATH) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> list[ManualEntry]:
        entries = _load_catalog(self._path)
        for i, entry in enumerate(entries):
            missing = REQUIRED_FIELDS - set(entry.keys())
            if missing:
                entry_id = entry.get("id", "?")
                msg = f"Catalog entry {i} ({entry_id}): missing fields: {missing}"
                raise ValueError(msg)
        return [ManualEntry(
            id=e["id"],
            file=e["file"],
            path=e["path"],
            manufacturer=e["manufacturer"],
            equipment_type=e["equipment_type"],
            language=e["language"],
            description=e.get("description", ""),
            title=e.get("title", ""),
        ) for e in entries]

    def add_entry(self, entry: ManualEntry) -> None:
        entries = self.load()
        entries.append(entry)
        self.save(entries)

    def _read_created(self) -> str:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text())
                return raw.get("created", str(date.today()))
            except (json.JSONDecodeError, KeyError):
                pass
        return str(date.today())

    def save(self, entries: list[ManualEntry]) -> None:
        data = {
            "version": "1.0",
            "created": self._read_created(),
            "manuals": [
                {
                    "id": e.id,
                    "title": e.title,
                    "file": e.file,
                    "path": e.path,
                    "manufacturer": e.manufacturer,
                    "equipment_type": e.equipment_type,
                    "language": e.language,
                    "description": e.description,
                }
                for e in entries
            ],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    def remove_entry(self, doc_id: str) -> bool:
        entries = self.load()
        filtered = [e for e in entries if e.id != doc_id]
        if len(filtered) == len(entries):
            return False
        self.save(filtered)
        return True

    def find_by_id(self, doc_id: str) -> ManualEntry | None:
        for e in self.load():
            if e.id == doc_id:
                return e
        return None


def _load_catalog(path: Path) -> list[dict]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text())
    return raw.get("manuals", [])

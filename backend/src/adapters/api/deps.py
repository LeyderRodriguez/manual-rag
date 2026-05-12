"""FastAPI dependency factories.

All service wiring lives here. Routers import only from this module,
never directly from infrastructure.
"""

import os
from functools import lru_cache
from pathlib import Path

from src.services.manual_service import ManualService
from src.services.rag_service import RAGService

STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "storage"))
TMP_DIR = STORAGE_PATH / "tmp"

_temp_store: dict[str, Path] = {}


@lru_cache
def get_rag_service() -> RAGService:
    return RAGService(storage_path=STORAGE_PATH)


def get_manual_service() -> ManualService:
    svc = get_rag_service()
    return ManualService(
        catalog_repo=svc.catalog,
        storage_path=svc.storage_path,
    )


def get_temp_store() -> dict[str, Path]:
    return _temp_store

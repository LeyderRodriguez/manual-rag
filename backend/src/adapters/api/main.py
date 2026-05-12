import os
import shutil

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.adapters.api.deps import TMP_DIR
from src.adapters.api.routers import documents, health, ingest, query

_CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Manual RAG API",
        description="RAG system for querying technical manuals",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    def cleanup_temp_files() -> None:
        if TMP_DIR.exists():
            shutil.rmtree(TMP_DIR, ignore_errors=True)

    app.include_router(health.router, tags=["system"])
    app.include_router(query.router, prefix="/query", tags=["query"])
    app.include_router(documents.router, prefix="/documents", tags=["documents"])
    app.include_router(ingest.router, prefix="/ingest", tags=["ingest"])

    return app


app = create_app()

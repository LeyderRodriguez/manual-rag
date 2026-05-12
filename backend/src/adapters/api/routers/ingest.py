from fastapi import APIRouter, Depends

from src.adapters.api.deps import get_rag_service
from src.adapters.api.schemas.ingest import IngestRequest, IngestResponse
from src.services.rag_service import RAGService

router = APIRouter()


@router.post("", response_model=IngestResponse)
def ingest(
    req: IngestRequest, svc: RAGService = Depends(get_rag_service)
) -> IngestResponse:
    result = svc.ingest(reset=req.reset)
    return IngestResponse(
        document_count=result.document_count,
        total_chunks=result.total_chunks,
    )

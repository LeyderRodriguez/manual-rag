from fastapi import APIRouter, Depends

from src.adapters.api.deps import get_rag_service
from src.adapters.api.schemas.query import QueryRequest, QueryResponse, SourceOut
from src.services.rag_service import RAGService

router = APIRouter()


@router.post("", response_model=QueryResponse)
def query(
    req: QueryRequest, svc: RAGService = Depends(get_rag_service)
) -> QueryResponse:
    answer = svc.query(req.question, manufacturer=req.manufacturer)
    return QueryResponse(
        answer=answer.text,
        sources=[
            SourceOut(doc_id=s.doc_id, page=s.page, score=s.score)
            for s in answer.sources
        ],
    )

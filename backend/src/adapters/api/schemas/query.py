from pydantic import BaseModel


class QueryRequest(BaseModel):
    question: str
    manufacturer: str | None = None


class SourceOut(BaseModel):
    doc_id: str
    page: str
    score: float


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceOut]

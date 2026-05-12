from pydantic import BaseModel


class IngestRequest(BaseModel):
    reset: bool = False


class IngestResponse(BaseModel):
    document_count: int
    total_chunks: int

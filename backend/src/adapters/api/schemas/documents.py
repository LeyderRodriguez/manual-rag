from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: str
    title: str
    manufacturer: str
    equipment_type: str
    language: str
    description: str


class ManufacturerOut(BaseModel):
    manufacturer: str
    equipment_types: list[str]
    count: int


class InferResponse(BaseModel):
    temp_id: str
    manufacturer: str
    equipment_type: str
    language: str
    title: str
    description: str


class ConfirmRequest(BaseModel):
    temp_id: str
    manufacturer: str
    equipment_type: str
    language: str
    title: str
    description: str


class ConfirmResponse(BaseModel):
    document_count: int
    total_chunks: int


class DeleteResponse(BaseModel):
    deleted_id: str
    document_count: int
    total_chunks: int

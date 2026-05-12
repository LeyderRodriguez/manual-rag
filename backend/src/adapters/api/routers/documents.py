import shutil
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from src.adapters.api.deps import (
    TMP_DIR,
    get_manual_service,
    get_rag_service,
    get_temp_store,
)
from src.adapters.api.schemas.documents import (
    ConfirmRequest,
    ConfirmResponse,
    DeleteResponse,
    DocumentOut,
    InferResponse,
    ManufacturerOut,
)
from src.core.models import InferredMetadata
from src.services.manual_service import ManualService
from src.services.rag_service import RAGService

router = APIRouter()


@router.get("", response_model=list[DocumentOut])
def list_documents(svc: RAGService = Depends(get_rag_service)) -> list[DocumentOut]:
    return [
        DocumentOut(
            id=e.id,
            title=e.title,
            manufacturer=e.manufacturer,
            equipment_type=e.equipment_type,
            language=e.language,
            description=e.description,
        )
        for e in svc.catalog.load()
    ]


@router.get("/manufacturers", response_model=list[ManufacturerOut])
def list_manufacturers(
    svc: RAGService = Depends(get_rag_service),
) -> list[ManufacturerOut]:
    return [
        ManufacturerOut(
            manufacturer=m["manufacturer"],
            equipment_types=sorted(m["equipment_types"]),
            count=m["count"],
        )
        for m in svc.list_manufacturers()
    ]


@router.delete("/{doc_id}", response_model=DeleteResponse)
def delete_document(
    doc_id: str,
    manual_svc: ManualService = Depends(get_manual_service),
) -> DeleteResponse:
    try:
        result = manual_svc.delete_document(doc_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return DeleteResponse(
        deleted_id=doc_id,
        document_count=result.document_count,
        total_chunks=result.total_chunks,
    )


@router.post("/infer", response_model=InferResponse)
async def infer(
    file: UploadFile = File(...),
    manual_svc: ManualService = Depends(get_manual_service),
    temp_store: dict = Depends(get_temp_store),
) -> InferResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    tmp_id = str(uuid.uuid4())
    tmp_subdir = TMP_DIR / tmp_id
    tmp_subdir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_subdir / file.filename
    tmp_path.write_bytes(await file.read())
    temp_store[tmp_id] = tmp_path

    metadata = manual_svc.extract_metadata(tmp_path)
    if metadata is None:
        shutil.rmtree(tmp_path.parent, ignore_errors=True)
        del temp_store[tmp_id]
        raise HTTPException(
            status_code=422, detail="Could not extract metadata from PDF"
        )

    return InferResponse(
        temp_id=tmp_id,
        manufacturer=metadata.manufacturer,
        equipment_type=metadata.equipment_type,
        language=metadata.language,
        title=metadata.title,
        description=metadata.description,
    )


@router.post("/confirm", response_model=ConfirmResponse)
def confirm(
    req: ConfirmRequest,
    manual_svc: ManualService = Depends(get_manual_service),
    temp_store: dict = Depends(get_temp_store),
) -> ConfirmResponse:
    tmp_path = temp_store.get(req.temp_id)
    if tmp_path is None or not tmp_path.exists():
        raise HTTPException(status_code=404, detail="temp_id not found or expired")

    metadata = InferredMetadata(
        manufacturer=req.manufacturer,
        equipment_type=req.equipment_type,
        language=req.language,
        title=req.title,
        description=req.description,
    )

    try:
        result = manual_svc.confirm_add(tmp_path, metadata)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    finally:
        shutil.rmtree(tmp_path.parent, ignore_errors=True)
        del temp_store[req.temp_id]

    return ConfirmResponse(
        document_count=result.document_count,
        total_chunks=result.total_chunks,
    )

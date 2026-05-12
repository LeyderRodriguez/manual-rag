# API Adapter — FastAPI

**Date:** 2026-05-12
**Status:** Implemented

---

## Stack

- **FastAPI** — framework
- **Uvicorn** — ASGI server
- **Pydantic** — schemas (separados de domain models en `src/core/`)
- **python-multipart** — file uploads para `/documents/infer`

---

## Arquitectura

La API es un inbound adapter en el patrón hexagonal, igual que el CLI:

```
src/adapters/api/
├── __init__.py              # exporta create_app()
├── main.py                  # create_app() + CORS + startup cleanup
├── deps.py                  # get_rag_service(), get_manual_service(), TMP_DIR
├── schemas/
│   ├── __init__.py
│   ├── query.py             # QueryRequest, QueryResponse, SourceOut
│   ├── documents.py         # DocumentOut, ManufacturerOut, Infer/Confirm/Delete
│   └── ingest.py            # IngestRequest, IngestResponse
└── routers/
    ├── __init__.py
    ├── health.py             # GET /health
    ├── query.py              # POST /query
    ├── documents.py          # GET /documents, /manufacturers, POST /infer, /confirm, DELETE /{id}
    └── ingest.py             # POST /ingest
```

### Reglas

- **Schemas ≠ Domain models**: los Pydantic son contratos HTTP, no se mezclan con las `@dataclass` de `core/models.py`
- **`deps.py`**: toda la inyección de servicios en un solo lugar. `get_rag_service()` singleton con `@lru_cache`
- **`create_app()` factory**: permite tests con `TestClient(create_app())` sin levantar servidor real

---

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/health` | Status del servidor |
| `POST` | `/query` | Consulta RAG. Body: `{question, manufacturer?, k?}` |
| `GET` | `/documents` | Lista todos los documentos indexados |
| `GET` | `/documents/manufacturers` | Fabricantes disponibles con sus tipos y conteos |
| `POST` | `/documents/infer` | Sube PDF (multipart), devuelve metadata inferida |
| `POST` | `/documents/confirm` | Confirma metadata e indexa el PDF |
| `DELETE` | `/documents/{doc_id}` | Elimina documento del catálogo, borra PDF y re-sincroniza ChromaDB |
| `POST` | `/ingest` | Re-indexa todo el catálogo. Body: `{reset?}` |

---

## POST /query

```json
{
  "question": "cómo configurar un PLC Siemens",
  "manufacturer": "siemens"
}
```

`manufacturer` opcional. Si se omite, busca en todos los documentos.

Respuesta:
```json
{
  "answer": "Para configurar el PLC...",
  "sources": [
    {"doc_id": "siemens_plc_s71200_manual_es", "page": "42", "score": 0.89}
  ]
}
```

---

## Flujo de add-manual (dos pasos)

### Paso 1: POST /documents/infer

Sube el PDF como multipart. El servidor:
1. Guarda el archivo en `storage/tmp/{uuid}/{original_filename}`
2. Extrae texto de páginas 3-5
3. Llama al LLM (llama-3.1-8b-instant) para inferir metadata
4. Devuelve la metadata inferida + un `temp_id`

```json
{
  "temp_id": "906b33dc-1462-452c-a91b-817abaaa61ab",
  "manufacturer": "nachi",
  "equipment_type": "robot",
  "language": "en",
  "title": "Robot Language Manual",
  "description": "Robot programming reference"
}
```

### Paso 2: POST /documents/confirm

Envía el `temp_id` + la metadata (corregida si es necesario):

```json
{
  "temp_id": "906b33dc-1462-452c-a91b-817abaaa61ab",
  "manufacturer": "nachi",
  "equipment_type": "robot",
  "language": "en",
  "title": "Robot Language Manual",
  "description": "Robot programming reference"
}
```

El servidor:
1. Copia el PDF de `storage/tmp/` a `data/manuals/{equipment_type}/{manufacturer}/{filename}`
2. Agrega entrada al catálogo (`data/_metadata/index.json`)
3. Ejecuta la ingest pipeline para chunquear, embedder e indexar en ChromaDB
4. Limpia el archivo temporal

Respuesta:
```json
{
  "document_count": 8,
  "total_chunks": 3284
}
```

---

## DELETE /documents/{doc_id}

Elimina un documento del sistema:

1. Busca la entrada en el catálogo por `doc_id`
2. Borra el PDF físico de `data/manuals/`
3. Borra la entrada del catálogo
4. Re-ingesta con `UPSERTS_AND_DELETE` para que ChromaDB elimine los chunks huérfanos

Respuesta:
```json
{
  "deleted_id": "nachi_robot_cfds_setup_en",
  "document_count": 6,
  "total_chunks": 2946
}
```

Errores:
- `404` si el `doc_id` no existe

---

## Cleanup de archivos temporales

- **Al startup**: `shutil.rmtree(TMP_DIR)` borra todo `storage/tmp/`
- **En `/infer`**: si falla la extracción de metadata, se limpia inmediatamente
- **En `/confirm`**: se limpia en `finally` (éxito o error)

---

## CORS

Orígenes permitidos configurable vía `CORS_ORIGINS` env var (default: `http://localhost:3000,http://localhost:5173`).

---

## Cómo levantar

```bash
# Desarrollo
uv run uvicorn src.adapters.api.main:app --reload

# Específico
uv run uvicorn src.adapters.api.main:app --reload --host 0.0.0.0 --port 8000
```

Swagger docs: http://localhost:8000/docs
Redoc: http://localhost:8000/redoc

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from src.core.interfaces import VectorStore
from src.core.settings import Settings, get_settings
from src.dependencies import get_vector_store
from src.middleware.rate_limit import UPLOAD_LIMIT, limiter
from src.models.collection import (
    CollectionCreateRequest,
    CollectionListResponse,
    UploadResponse,
)

router = APIRouter(prefix="/collections", tags=["collections"])


@router.get("", response_model=CollectionListResponse)
def list_collections(
    store: VectorStore = Depends(get_vector_store),
) -> CollectionListResponse:
    return CollectionListResponse(collections=store.list_collections())


@router.post("", response_model=CollectionListResponse, status_code=201)
def create_collection(
    req: CollectionCreateRequest,
    store: VectorStore = Depends(get_vector_store),
) -> CollectionListResponse:
    if store.collection_exists(req.name):
        raise HTTPException(status_code=409, detail="Coleção já existe.")
    store.create_collection(req.name, vector_size=req.vector_size)
    return CollectionListResponse(collections=store.list_collections())


@router.post("/{name}/documents", response_model=UploadResponse)
@limiter.limit(UPLOAD_LIMIT)
async def upload_document(
    request: Request,  # exigido pelo slowapi
    name: str,
    file: UploadFile = File(...),
    store: VectorStore = Depends(get_vector_store),
    settings: Settings = Depends(get_settings),
) -> UploadResponse:
    # Valida formato do nome da collection (mesma regra do create)
    import re
    if not re.match(r"^[a-zA-Z0-9_-]{1,64}$", name):
        raise HTTPException(
            status_code=400,
            detail="Nome de coleção inválido (use [a-zA-Z0-9_-], 1-64 chars).",
        )
    if not store.collection_exists(name):
        raise HTTPException(status_code=404, detail="Coleção não encontrada.")

    original_name = file.filename or "uploaded-file"
    suffix = Path(original_name).suffix
    contents = await file.read()

    # Limite de tamanho de upload (env: MAX_UPLOAD_MB)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Upload excede o limite de {settings.max_upload_mb} MB.",
        )

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name
    try:
        chunks = store.upload_file(name, tmp_path, source_name=original_name)
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Arquivo não é texto utf-8. Suportado: .txt, .md, .pdf.",
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    return UploadResponse(collection=name, chunks=chunks)

"""Knowledge-base document routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Response, UploadFile

from app.api.deps import Admin, DbSession, Manager
from app.core.config import get_settings
from app.core.errors import BadRequestError
from app.database.session import get_session_factory
from app.schemas.admin import DocumentOut
from app.services import knowledge as kb
from app.services.embeddings import get_embedding_client
from app.services.storage import StorageClient, get_storage

Storage = Annotated[StorageClient, Depends(get_storage)]

router = APIRouter()


def _process_in_background(document_id: uuid.UUID, data: bytes) -> None:
    db = get_session_factory()()
    try:
        kb.process_document(db, get_embedding_client(), document_id, data)
    finally:
        db.close()


@router.get("/documents", response_model=list[DocumentOut])
def admin_list_documents(admin: Admin, db: DbSession) -> list:
    return kb.list_documents(db)


@router.post("/documents", response_model=DocumentOut, status_code=202)
async def admin_upload_document(
    admin: Manager, db: DbSession, storage: Storage, background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form(max_length=200)] = None,
):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise BadRequestError(f"The file is larger than {get_settings().max_upload_mb} MB.")
    doc = kb.upload_document(db, storage, filename=file.filename or "document.pdf", title=title, data=data,
                             access_token=admin.access_token, uploaded_by=admin.user_id)
    background.add_task(_process_in_background, doc.id, data)
    return doc


@router.get("/documents/{document_id}", response_model=DocumentOut)
def admin_get_document(document_id: uuid.UUID, admin: Admin, db: DbSession):
    return kb.get_document(db, document_id)


@router.post("/documents/{document_id}/reprocess", response_model=DocumentOut, status_code=202)
def admin_reprocess_document(document_id: uuid.UUID, admin: Manager, db: DbSession, storage: Storage,
                             background: BackgroundTasks):
    doc, data = kb.restart_processing(db, storage, document_id, admin.access_token)
    background.add_task(_process_in_background, doc.id, data)
    return doc


@router.delete("/documents/{document_id}", status_code=204)
def admin_delete_document(document_id: uuid.UUID, admin: Manager, db: DbSession, storage: Storage) -> Response:
    kb.delete_document(db, storage, document_id, admin.access_token)
    return Response(status_code=204)

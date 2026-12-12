"""Admin API. Every route except login/refresh requires a verified Supabase admin session."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, Response, UploadFile
from sqlalchemy import func, select

from app.api.deps import Admin, DbSession, Manager, client_ip
from app.core.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.database.session import get_session_factory
from app.models.conversation import Conversation, Message
from app.models.knowledge import KnowledgeDocument
from app.schemas.admin import (
    AdminMe,
    DocumentOut,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    DailyConversations,
    Overview,
    RefreshRequest,
    SessionOut,
)
from app.schemas.test_drive import TestDriveOut, TestDriveStatus, TestDriveUpdate
from app.schemas.vehicle import VehicleCreate, VehicleFilters, VehicleOut, VehicleUpdate
from app.services import auth as auth_svc
from app.services import knowledge as kb
from app.services import test_drives as td
from app.services import vehicles as vsvc
from app.services.embeddings import EmbeddingClient, get_embedding_client
from app.services.images import ImageStore, MAX_IMAGE_BYTES, get_image_store, validate_image
from app.services.storage import StorageClient, get_storage

router = APIRouter(prefix="/api/admin", tags=["admin"])

Storage = Annotated[StorageClient, Depends(get_storage)]
Embedder = Annotated[EmbeddingClient, Depends(get_embedding_client)]


# ---------- auth ---------------------------------------------------------------------------

def _session_out(db, tokens: dict, verifier) -> SessionOut:
    principal = auth_svc.authorize_admin(db, verifier, tokens["access_token"])
    return SessionOut(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        expires_at=tokens.get("expires_at"),
        email=principal.email,
        role=principal.role,
    )


@router.post("/auth/login", response_model=SessionOut)
def login(payload: LoginRequest, request: Request, db: DbSession,
          verifier: Annotated[auth_svc.TokenVerifier, Depends(auth_svc.get_token_verifier)]) -> SessionOut:
    email = payload.email.strip().lower()
    keys = (f"ip:{client_ip(request)}", f"email:{email}")
    auth_svc.login_limiter.check(*keys)
    tokens = auth_svc.password_login(email, payload.password)
    session = _session_out(db, tokens, verifier)  # 403 for valid users who are not admins
    auth_svc.login_limiter.reset(*keys)
    return session


@router.post("/auth/refresh", response_model=SessionOut)
def refresh(payload: RefreshRequest, db: DbSession,
            verifier: Annotated[auth_svc.TokenVerifier, Depends(auth_svc.get_token_verifier)]) -> SessionOut:
    return _session_out(db, auth_svc.refresh_session(payload.refresh_token), verifier)


@router.post("/auth/forgot-password", status_code=202)
def forgot_password(payload: ForgotPasswordRequest, request: Request) -> dict:
    """Email a recovery link. The answer is identical for known and unknown emails."""
    email = payload.email.strip().lower()
    auth_svc.login_limiter.check(f"recover-ip:{client_ip(request)}", f"recover-email:{email}")
    auth_svc.request_password_recovery(email)
    return {"status": "If that email belongs to an admin account, a reset link has been sent."}


@router.post("/auth/reset-password", status_code=204)
def reset_password(payload: ResetPasswordRequest, request: Request,
                   verifier: Annotated[auth_svc.TokenVerifier, Depends(auth_svc.get_token_verifier)]) -> Response:
    """Set a new password using the token from the recovery email."""
    auth_svc.login_limiter.check(f"reset-ip:{client_ip(request)}")
    auth_svc.set_new_password(verifier, payload.access_token, payload.password)
    return Response(status_code=204)


@router.post("/auth/logout", status_code=204)
def logout(request: Request) -> Response:
    """Revoke the caller's Supabase session. Needs only a bearer token (an expired one is simply ignored)."""
    header = request.headers.get("Authorization", "")
    token = header.partition(" ")[2].strip()
    if token:
        auth_svc.revoke_session(token)
    return Response(status_code=204)


@router.get("/me", response_model=AdminMe)
def me(admin: Admin) -> AdminMe:
    return AdminMe(user_id=admin.user_id, email=admin.email, role=admin.role)


# ---------- overview -----------------------------------------------------------------------

@router.get("/overview", response_model=Overview)
def overview(admin: Admin, db: DbSession) -> Overview:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    conv_rows = db.execute(select(Conversation.channel, Conversation.status, func.count())
                           .group_by(Conversation.channel, Conversation.status)).all()
    conversations = {"total": 0, "website": 0, "whatsapp": 0, "handover": 0}
    for channel, status, n in conv_rows:
        conversations["total"] += n
        conversations[channel] = conversations.get(channel, 0) + n
        if status == "handover":
            conversations["handover"] += n
    conversations["last_7_days"] = db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.created_at >= since)) or 0
    today = datetime.now(timezone.utc).date()
    days = {today - timedelta(days=i): DailyConversations(date=(today - timedelta(days=i)).isoformat()) for i in range(6, -1, -1)}
    for channel, created in db.execute(select(Conversation.channel, Conversation.created_at)
                                       .where(Conversation.created_at >= since.replace(hour=0, minute=0, second=0, microsecond=0))):
        point = days.get(created.date())
        if point is not None and channel in ("website", "whatsapp"):
            setattr(point, channel, getattr(point, channel) + 1)
    return Overview(
        daily=list(days.values()),
        vehicles=vsvc.count_vehicles(db),
        test_drives=td.count_by_status(db),
        conversations=conversations,
        documents=kb.count_documents(db),
    )


# ---------- vehicles -----------------------------------------------------------------------

@router.get("/vehicles", response_model=list[VehicleOut])
def admin_list_vehicles(admin: Admin, db: DbSession, filters: Annotated[VehicleFilters, Query()],
                        include_inactive: bool = True) -> list:
    filters = filters.model_copy(update={"limit": 50 if filters.limit == 10 else filters.limit, "include_sold": True})
    return vsvc.search_vehicles(db, filters, include_inactive=include_inactive)


@router.post("/vehicles", response_model=VehicleOut, status_code=201)
def admin_create_vehicle(payload: VehicleCreate, admin: Manager, db: DbSession):
    return vsvc.create_vehicle(db, payload)


@router.post("/vehicles/images", status_code=201)
async def admin_upload_vehicle_image(
    admin: Manager, store: Annotated[ImageStore, Depends(get_image_store)], file: Annotated[UploadFile, File()],
) -> dict:
    """Upload one image to Cloudinary; the returned URL is then saved on the vehicle."""
    data = await file.read(MAX_IMAGE_BYTES + 1)
    content_type = validate_image(data)
    return {"url": store.upload(data, content_type)}


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut)
def admin_get_vehicle(vehicle_id: uuid.UUID, admin: Admin, db: DbSession):
    return vsvc.get_vehicle(db, vehicle_id, include_inactive=True)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def admin_update_vehicle(vehicle_id: uuid.UUID, payload: VehicleUpdate, admin: Manager, db: DbSession):
    return vsvc.update_vehicle(db, vehicle_id, payload)


@router.post("/vehicles/{vehicle_id}/deactivate", response_model=VehicleOut)
def admin_deactivate_vehicle(vehicle_id: uuid.UUID, admin: Manager, db: DbSession):
    return vsvc.deactivate_vehicle(db, vehicle_id)


# ---------- test drives --------------------------------------------------------------------

@router.get("/test-drives", response_model=list[TestDriveOut])
def admin_list_test_drives(admin: Admin, db: DbSession, status: TestDriveStatus | None = None,
                           limit: Annotated[int, Query(ge=1, le=200)] = 100,
                           offset: Annotated[int, Query(ge=0)] = 0) -> list:
    return td.list_test_drives(db, status, limit, offset)


@router.patch("/test-drives/{request_id}", response_model=TestDriveOut)
def admin_update_test_drive(request_id: uuid.UUID, payload: TestDriveUpdate, admin: Admin, db: DbSession):
    return td.update_test_drive(db, request_id, payload)


# ---------- knowledge base -----------------------------------------------------------------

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
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    return doc


@router.post("/documents/{document_id}/reprocess", response_model=DocumentOut, status_code=202)
def admin_reprocess_document(document_id: uuid.UUID, admin: Manager, db: DbSession, storage: Storage,
                             background: BackgroundTasks):
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None or not doc.storage_path:
        raise NotFoundError("Document not found.")
    if doc.status == "processing":
        raise BadRequestError("This document is already being processed.")
    data = storage.download(doc.storage_path, admin.access_token)
    doc.status, doc.error_message = "uploaded", None
    db.commit()
    background.add_task(_process_in_background, doc.id, data)
    db.refresh(doc)
    return doc


@router.delete("/documents/{document_id}", status_code=204)
def admin_delete_document(document_id: uuid.UUID, admin: Manager, db: DbSession, storage: Storage) -> Response:
    kb.delete_document(db, storage, document_id, admin.access_token)
    return Response(status_code=204)

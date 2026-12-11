"""Admin API. Every route except login/refresh requires a verified Supabase admin session."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, Response, UploadFile
from sqlalchemy import func, select

from app.api.deps import Admin, DbSession, client_ip
from app.core.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.database.session import get_session_factory
from app.models.conversation import Conversation, Message
from app.models.knowledge import KnowledgeDocument
from app.models.whatsapp import WhatsAppMessage
from app.schemas.admin import (
    AdminMe,
    ConversationDetail,
    ConversationStatusUpdate,
    ConversationSummary,
    DocumentOut,
    LoginRequest,
    Overview,
    RefreshRequest,
    SessionOut,
)
from app.schemas.test_drive import TestDriveOut, TestDriveStatus, TestDriveUpdate
from app.schemas.vehicle import VehicleCreate, VehicleFilters, VehicleOut, VehicleUpdate
from app.services.attachments import markdown_to_plain
from app.services import auth as auth_svc
from app.services import knowledge as kb
from app.services import test_drives as td
from app.services import vehicles as vsvc
from app.services.embeddings import EmbeddingClient, get_embedding_client
from app.services.handover import set_conversation_status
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


@router.get("/me", response_model=AdminMe)
def me(admin: Admin) -> AdminMe:
    return AdminMe(user_id=admin.user_id, email=admin.email)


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
    return Overview(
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
def admin_create_vehicle(payload: VehicleCreate, admin: Admin, db: DbSession):
    return vsvc.create_vehicle(db, payload)


@router.post("/vehicles/images", status_code=201)
async def admin_upload_vehicle_image(
    admin: Admin, store: Annotated[ImageStore, Depends(get_image_store)], file: Annotated[UploadFile, File()],
) -> dict:
    """Upload one image to Cloudinary; the returned URL is then saved on the vehicle."""
    data = await file.read(MAX_IMAGE_BYTES + 1)
    content_type = validate_image(data)
    return {"url": store.upload(data, content_type)}


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut)
def admin_get_vehicle(vehicle_id: uuid.UUID, admin: Admin, db: DbSession):
    return vsvc.get_vehicle(db, vehicle_id, include_inactive=True)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def admin_update_vehicle(vehicle_id: uuid.UUID, payload: VehicleUpdate, admin: Admin, db: DbSession):
    return vsvc.update_vehicle(db, vehicle_id, payload)


@router.post("/vehicles/{vehicle_id}/deactivate", response_model=VehicleOut)
def admin_deactivate_vehicle(vehicle_id: uuid.UUID, admin: Admin, db: DbSession):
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


# ---------- conversations ------------------------------------------------------------------

@router.get("/conversations", response_model=list[ConversationSummary])
def admin_list_conversations(
    admin: Admin, db: DbSession,
    channel: Annotated[str | None, Query(pattern=r"^(website|whatsapp)$")] = None,
    status: Annotated[str | None, Query(pattern=r"^(active|handover|closed)$")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ConversationSummary]:
    counts = (select(Message.conversation_id, func.count().label("n"), func.max(Message.created_at).label("last_at"))
              .group_by(Message.conversation_id).subquery())
    stmt = (select(Conversation, counts.c.n)
            .outerjoin(counts, counts.c.conversation_id == Conversation.id)
            .order_by(Conversation.updated_at.desc()).limit(limit).offset(offset))
    if channel:
        stmt = stmt.where(Conversation.channel == channel)
    if status:
        stmt = stmt.where(Conversation.status == status)
    rows = db.execute(stmt).all()
    out = []
    for conv, n in rows:
        last = db.scalars(select(Message.content).where(Message.conversation_id == conv.id)
                          .order_by(Message.created_at.desc()).limit(1)).first()
        out.append(ConversationSummary(
            id=conv.id, channel=conv.channel, customer_ref=conv.customer_ref, status=conv.status,
            handover_reason=conv.handover_reason, handover_requested_at=conv.handover_requested_at,
            message_count=n or 0, last_message=markdown_to_plain(last or "")[:160] or None,
            created_at=conv.created_at, updated_at=conv.updated_at,
        ))
    return out


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def admin_get_conversation(conversation_id: uuid.UUID, admin: Admin, db: DbSession) -> ConversationDetail:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise NotFoundError("Conversation not found.")
    delivery: dict = {}
    if conv.channel == "whatsapp":
        rank = {"failed": 4, "accepted": 0, "sent": 1, "delivered": 2, "read": 3}
        for row in db.scalars(select(WhatsAppMessage).where(WhatsAppMessage.conversation_id == conv.id,
                                                            WhatsAppMessage.message_id.isnot(None))):
            # A reply can be several WhatsApp messages (text parts, photos): show the least advanced
            # status, or "failed" if any part failed.
            prev = delivery.get(row.message_id)
            if prev is None or row.status == "failed" or (prev != "failed" and rank.get(row.status, 0) < rank.get(prev, 0)):
                delivery[row.message_id] = row.status
    return ConversationDetail(
        id=conv.id, channel=conv.channel, customer_ref=conv.customer_ref, status=conv.status,
        handover_reason=conv.handover_reason, handover_requested_at=conv.handover_requested_at,
        created_at=conv.created_at, updated_at=conv.updated_at,
        messages=[{"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at,
                   "metadata": {**(m.meta or {}), **({"whatsapp_delivery": delivery[m.id]} if m.id in delivery else {})}}
                  for m in conv.messages],
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummary)
def admin_update_conversation(conversation_id: uuid.UUID, payload: ConversationStatusUpdate, admin: Admin,
                              db: DbSession) -> ConversationSummary:
    conv = set_conversation_status(db, conversation_id, payload.status)
    n = db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == conv.id)) or 0
    return ConversationSummary(
        id=conv.id, channel=conv.channel, customer_ref=conv.customer_ref, status=conv.status,
        handover_reason=conv.handover_reason, handover_requested_at=conv.handover_requested_at,
        message_count=n, last_message=None, created_at=conv.created_at, updated_at=conv.updated_at,
    )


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
    admin: Admin, db: DbSession, storage: Storage, background: BackgroundTasks,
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
def admin_reprocess_document(document_id: uuid.UUID, admin: Admin, db: DbSession, storage: Storage,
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
def admin_delete_document(document_id: uuid.UUID, admin: Admin, db: DbSession, storage: Storage) -> Response:
    kb.delete_document(db, storage, document_id, admin.access_token)
    return Response(status_code=204)

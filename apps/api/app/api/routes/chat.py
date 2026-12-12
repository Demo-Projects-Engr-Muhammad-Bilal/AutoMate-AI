import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, limit_public_reads
from app.database.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse, ConversationOut, MessageOut
from app.services import rate_limit
from app.services.conversation import get_customer_conversation, handle_customer_message
from app.services.llm import LLMClient, get_llm_client
from app.services.memory import forget_website_customer

router = APIRouter(prefix="/api", tags=["chat"])

DbSession = Annotated[Session, Depends(get_db)]
SessionId = Annotated[str, Query(min_length=16, max_length=120, pattern=r"^[A-Za-z0-9_-]+$")]


@router.post("/chat", response_model=ChatResponse)
def send_chat_message(
    payload: ChatRequest, request: Request, db: DbSession, llm: Annotated[LLMClient, Depends(get_llm_client)]
) -> ChatResponse:
    rate_limit.check_chat(client_ip(request), payload.session_id, payload.message,
                          new_conversation=payload.conversation_id is None)
    conversation, reply = handle_customer_message(
        db,
        llm,
        channel="website",
        text=payload.message,
        conversation_id=payload.conversation_id,
        customer_ref=payload.session_id,
    )
    return ChatResponse(conversation_id=conversation.id, status=conversation.status,
                        reply=MessageOut.model_validate(reply) if reply else None)


@router.get("/conversations/{conversation_id}", response_model=ConversationOut,
            dependencies=[Depends(limit_public_reads)])
def read_conversation(
    conversation_id: uuid.UUID,
    db: DbSession,
    session_id: SessionId,
) -> ConversationOut:
    conversation = get_customer_conversation(db, conversation_id, "website", session_id)
    return ConversationOut.model_validate(conversation)


@router.delete("/chat", status_code=204, dependencies=[Depends(limit_public_reads)])
def delete_chat(db: DbSession, session_id: SessionId) -> None:
    """Forget this browser: its chats and the assistant's notes about it."""
    forget_website_customer(db, session_id)

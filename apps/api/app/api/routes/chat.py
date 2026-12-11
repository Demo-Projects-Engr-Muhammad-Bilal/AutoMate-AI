import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse, ConversationOut, MessageOut
from app.services.conversation import get_customer_conversation, handle_customer_message
from app.services.llm import LLMClient, get_llm_client

router = APIRouter(prefix="/api", tags=["chat"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/chat", response_model=ChatResponse)
def send_chat_message(
    payload: ChatRequest, db: DbSession, llm: Annotated[LLMClient, Depends(get_llm_client)]
) -> ChatResponse:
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


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
def read_conversation(
    conversation_id: uuid.UUID,
    db: DbSession,
    session_id: Annotated[str, Query(min_length=16, max_length=120, pattern=r"^[A-Za-z0-9_-]+$")],
) -> ConversationOut:
    conversation = get_customer_conversation(db, conversation_id, "website", session_id)
    return ConversationOut.model_validate(conversation)

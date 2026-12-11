"""WhatsApp Cloud API webhook: Meta's verification handshake and signed event delivery."""

import hmac
import json
import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from fastapi.responses import PlainTextResponse

from app.core.config import get_settings
from app.core.errors import AuthenticationError, BadRequestError, PermissionDeniedError, ServiceNotConfiguredError
from app.database.session import get_session_factory
from app.integrations.whatsapp import WhatsAppSender, get_whatsapp_sender
from app.services import whatsapp as wa
from app.services.llm import LLMClient, get_llm_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/whatsapp", tags=["whatsapp"])

MAX_BODY_BYTES = 1_000_000


@router.get("/webhook", response_class=PlainTextResponse)
def verify_webhook(
    mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    token: Annotated[str | None, Query(alias="hub.verify_token", max_length=256)] = None,
    challenge: Annotated[str | None, Query(alias="hub.challenge", max_length=256)] = None,
) -> str:
    settings = get_settings()
    if not settings.whatsapp_verify_token:
        raise ServiceNotConfiguredError("WhatsApp is not configured (WHATSAPP_VERIFY_TOKEN).")
    logger.info("WhatsApp webhook verification request mode=%s", mode)
    if mode != "subscribe" or not token or not challenge or not hmac.compare_digest(token, settings.whatsapp_verify_token):
        raise PermissionDeniedError("Webhook verification failed.")
    return challenge


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    background: BackgroundTasks,
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    sender: Annotated[WhatsAppSender | None, Depends(get_whatsapp_sender)],
) -> dict:
    settings = get_settings()
    if not settings.whatsapp_app_secret:
        raise ServiceNotConfiguredError("WhatsApp is not configured (WHATSAPP_APP_SECRET).")
    raw = await request.body()
    has_sig = bool(request.headers.get("x-hub-signature-256"))
    logger.info("WhatsApp webhook POST received bytes=%d signature_header=%s", len(raw), has_sig)
    if len(raw) > MAX_BODY_BYTES:
        raise BadRequestError("Payload too large.")
    if not wa.valid_signature(raw, request.headers.get("x-hub-signature-256"), settings.whatsapp_app_secret):
        logger.warning("Rejected WhatsApp webhook: missing or invalid signature (bytes=%d, header_present=%s)",
                       len(raw), has_sig)
        raise AuthenticationError("Invalid webhook signature.")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise BadRequestError("Invalid JSON.") from None

    batch = wa.parse_webhook(payload)
    session_factory = get_session_factory()
    queued = duplicates = 0
    with session_factory() as db:
        for status in batch.statuses:
            wa.apply_status(db, status)
        for msg in batch.messages:
            if wa.claim_inbound(db, msg):
                background.add_task(wa.process_inbound, session_factory, llm, sender, msg,
                                    settings.whatsapp_allowed_list or None)
                queued += 1
            else:
                duplicates += 1
    logger.info("WhatsApp webhook accepted: messages=%d queued=%d duplicates=%d statuses=%d",
                len(batch.messages), queued, duplicates, len(batch.statuses))
    # Always 200 quickly: Meta retries anything else, and replies are sent from the background task.
    return {"status": "ok", "queued": queued, "duplicates": duplicates, "statuses": len(batch.statuses)}

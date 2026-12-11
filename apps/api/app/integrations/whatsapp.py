"""Meta WhatsApp Cloud API client (outbound messages only).

Credentials come from the backend environment and are never logged. Transient failures
(timeouts, HTTP 429 and 5xx) are retried with a short backoff; other errors are raised
with Meta's error code and title so the caller can record why a message failed.
"""

import logging
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.facebook.com"
MAX_TEXT = 4096
MAX_CAPTION = 1024


class WhatsAppSendError(Exception):
    def __init__(self, message: str, *, code: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class WhatsAppSender(Protocol):
    def send_text(self, to: str, body: str) -> str: ...

    def send_image(self, to: str, link: str, caption: str | None = None) -> str: ...


@dataclass
class CloudAPIClient:
    access_token: str
    phone_number_id: str
    graph_version: str = "v24.0"
    timeout: float = 15.0
    attempts: int = 3
    backoff_seconds: float = 1.0

    @property
    def url(self) -> str:
        return f"{GRAPH_BASE}/{self.graph_version}/{self.phone_number_id}/messages"

    def _post(self, payload: dict) -> str:
        headers = {"Authorization": f"Bearer {self.access_token}", "Content-Type": "application/json"}
        last: WhatsAppSendError | None = None
        for attempt in range(1, self.attempts + 1):
            try:
                res = httpx.post(self.url, json=payload, headers=headers, timeout=self.timeout)
            except httpx.HTTPError as exc:
                last = WhatsAppSendError(f"Network error: {type(exc).__name__}", retryable=True)
            else:
                if res.status_code < 300:
                    try:
                        return res.json()["messages"][0]["id"]
                    except (ValueError, KeyError, IndexError):
                        raise WhatsAppSendError("Unexpected response from WhatsApp") from None
                err = {}
                try:
                    err = res.json().get("error", {})
                except ValueError:
                    pass
                code = err.get("code")
                title = err.get("error_user_title") or err.get("message") or f"HTTP {res.status_code}"
                retryable = res.status_code == 429 or res.status_code >= 500
                last = WhatsAppSendError(f"{title} (code {code}, HTTP {res.status_code})", code=code, retryable=retryable)
            logger.warning("WhatsApp send failed attempt=%s retryable=%s: %s", attempt, last.retryable, last)
            if not last.retryable or attempt == self.attempts:
                break
            time.sleep(self.backoff_seconds * 2 ** (attempt - 1))
        raise last  # type: ignore[misc]

    def send_text(self, to: str, body: str) -> str:
        return self._post({"messaging_product": "whatsapp", "recipient_type": "individual", "to": to,
                           "type": "text", "text": {"preview_url": False, "body": body[:MAX_TEXT]}})

    def send_image(self, to: str, link: str, caption: str | None = None) -> str:
        image = {"link": link}
        if caption:
            image["caption"] = caption[:MAX_CAPTION]
        return self._post({"messaging_product": "whatsapp", "recipient_type": "individual", "to": to,
                           "type": "image", "image": image})


@lru_cache
def _client(token: str, phone_id: str, version: str, timeout: float) -> CloudAPIClient:
    return CloudAPIClient(token, phone_id, version, timeout)


def get_whatsapp_sender() -> WhatsAppSender | None:
    """FastAPI dependency. None when sending is not configured (messages are then logged as failed)."""
    s = get_settings()
    if not s.whatsapp_send_configured:
        return None
    return _client(s.whatsapp_access_token, s.whatsapp_phone_number_id, s.whatsapp_graph_version,
                   s.whatsapp_timeout_seconds)

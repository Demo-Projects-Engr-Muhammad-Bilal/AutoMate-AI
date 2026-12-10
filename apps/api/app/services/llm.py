"""LLM service layer.

The rest of the app depends only on the `LLMClient` protocol, so the Gemini
implementation can be swapped for the offline mock in tests and local dev.
"""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Protocol

from app.core.config import get_settings
from app.core.errors import AIRateLimitedError, AIServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


class LLMClient(Protocol):
    name: str

    def generate(self, system_prompt: str, history: list[ChatTurn]) -> str: ...


class GeminiClient:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: float):
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000))
        )

    def generate(self, system_prompt: str, history: list[ChatTurn]) -> str:
        from google.genai import errors as genai_errors

        types = self._types
        contents = [
            types.Content(role="model" if turn.role == "assistant" else "user", parts=[types.Part(text=turn.content)])
            for turn in history
        ]
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.3),
            )
        except genai_errors.APIError as exc:
            # Log status only; provider messages can echo request content.
            logger.warning("Gemini API error status=%s", getattr(exc, "code", "unknown"))
            if getattr(exc, "code", None) == 429:
                raise AIRateLimitedError() from exc
            raise AIServiceUnavailableError() from exc
        except Exception as exc:  # network errors, timeouts
            logger.warning("Gemini request failed: %s", type(exc).__name__)
            raise AIServiceUnavailableError() from exc

        text = (response.text or "").strip()
        if not text:
            logger.warning("Gemini returned an empty response")
            raise AIServiceUnavailableError()
        return text


class MockLLMClient:
    """Deterministic offline provider. Never used in production (see Settings)."""

    name = "mock"

    def generate(self, system_prompt: str, history: list[ChatTurn]) -> str:
        last_user = next((t.content for t in reversed(history) if t.role == "user"), "")
        turns = sum(1 for t in history if t.role == "user")
        return f"[mock assistant] You said: \"{last_user}\" (message {turns} in this conversation)."


@lru_cache
def get_llm_client() -> LLMClient:
    settings = get_settings()
    if settings.llm_provider == "mock":
        return MockLLMClient()
    if not settings.gemini_api_key:
        raise AIServiceUnavailableError("The assistant is not configured yet (missing Gemini API key).")
    return GeminiClient(settings.gemini_api_key, settings.gemini_model, settings.gemini_timeout_seconds)

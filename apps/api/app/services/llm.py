"""LLM service layer.

The rest of the app depends only on the `LLMClient` protocol, so the Gemini
implementation can be swapped for the offline mock in tests and local dev.
"""

import logging
import time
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

    # Gemini returns 500/503 ("high demand") during load spikes; these are worth a retry.
    RETRYABLE_STATUS = {500, 502, 503, 504}

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float,
        fallback_models: list[str] | None = None,
        retries_per_model: int = 2,
        backoff_seconds: float = 1.0,
    ):
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        self._models = [model, *[m for m in (fallback_models or []) if m != model]]
        self._retries = max(1, retries_per_model)
        self._backoff = backoff_seconds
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
        config = types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.3)

        last_error: Exception | None = None
        rate_limited = False
        for model in self._models:
            for attempt in range(1, self._retries + 1):
                try:
                    response = self._client.models.generate_content(model=model, contents=contents, config=config)
                except genai_errors.APIError as exc:
                    status = getattr(exc, "code", None)
                    # Log status only; provider messages can echo request content.
                    logger.warning("Gemini API error model=%s status=%s attempt=%s", model, status, attempt)
                    last_error = exc
                    if status == 429:
                        rate_limited = True
                        break  # quota is per model: try the next model, don't hammer this one
                    if status in self.RETRYABLE_STATUS and attempt < self._retries:
                        time.sleep(self._backoff * attempt)
                        continue
                    if status in self.RETRYABLE_STATUS or status == 404:
                        break  # overloaded or unknown model: try the next model
                    raise AIServiceUnavailableError() from exc  # 400/401/403: retrying won't help
                except Exception as exc:  # network errors, timeouts
                    logger.warning("Gemini request failed model=%s: %s", model, type(exc).__name__)
                    last_error = exc
                    break
                else:
                    text = (response.text or "").strip()
                    if text:
                        if model != self._model:
                            logger.info("Gemini answered with fallback model=%s", model)
                        return text
                    logger.warning("Gemini returned an empty response model=%s", model)
                    last_error = None
                    break

        if rate_limited:
            raise AIRateLimitedError() from last_error
        raise AIServiceUnavailableError() from last_error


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
    return GeminiClient(
        settings.gemini_api_key,
        settings.gemini_model,
        settings.gemini_timeout_seconds,
        fallback_models=settings.gemini_fallback_model_list,
    )

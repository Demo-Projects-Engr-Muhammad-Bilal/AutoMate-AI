"""LLM service layer.

The rest of the app depends only on the `LLMClient` protocol, so the Gemini
implementation can be swapped for the offline mock in tests and local dev.

A conversation sent to the model is a list of `Turn`s:
- `ChatTurn`: stored customer / assistant text,
- `LLMResponse`: a model turn produced during this agent run (may contain tool calls),
- `ToolResult`: the backend's answer to one tool call.
"""

import json
import logging
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal, Protocol, Union

from app.core.config import get_settings
from app.core.errors import AIRateLimitedError, AIServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict  # JSON Schema of the arguments


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str | None = None
    raw: Any = None  # provider-native turn, replayed verbatim (Gemini needs its thought signatures)


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    name: str
    result: dict


Turn = Union[ChatTurn, LLMResponse, ToolResult]


class LLMClient(Protocol):
    name: str

    def generate(self, system_prompt: str, history: list[Turn], tools: list[ToolSpec] | None = None) -> LLMResponse: ...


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

    # ----- conversion -------------------------------------------------------------------

    def _contents(self, history: list[Turn]) -> list:
        types = self._types
        contents: list = []
        for turn in history:
            if isinstance(turn, ChatTurn):
                role = "model" if turn.role == "assistant" else "user"
                contents.append(types.Content(role=role, parts=[types.Part(text=turn.content)]))
            elif isinstance(turn, LLMResponse):
                if turn.raw is not None:
                    contents.append(turn.raw)
                else:
                    parts = [types.Part(text=turn.text)] if turn.text else []
                    parts += [
                        types.Part(function_call=types.FunctionCall(id=c.id, name=c.name, args=c.args))
                        for c in turn.tool_calls
                    ]
                    contents.append(types.Content(role="model", parts=parts))
            else:  # ToolResult: consecutive results share one user turn
                part = types.Part(
                    function_response=types.FunctionResponse(id=turn.call_id or None, name=turn.name, response=turn.result)
                )
                previous = contents[-1] if contents else None
                if previous is not None and previous.role == "user" and all(p.function_response for p in previous.parts):
                    previous.parts.append(part)
                else:
                    contents.append(types.Content(role="user", parts=[part]))
        return contents

    def _config(self, system_prompt: str, tools: list[ToolSpec] | None):
        types = self._types
        kwargs: dict[str, Any] = {"system_instruction": system_prompt, "temperature": 0.3}
        if tools:
            kwargs["tools"] = [
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.parameters)
                        for t in tools
                    ]
                )
            ]
            kwargs["automatic_function_calling"] = types.AutomaticFunctionCallingConfig(disable=True)
        return types.GenerateContentConfig(**kwargs)

    @staticmethod
    def _parse(response, model: str) -> LLMResponse | None:
        candidates = getattr(response, "candidates", None) or []
        content = candidates[0].content if candidates and candidates[0].content else None
        if content is None:
            text = (getattr(response, "text", None) or "").strip()
            return LLMResponse(text=text, model=model) if text else None
        texts, calls = [], []
        for i, part in enumerate(content.parts or []):
            if part.function_call:
                fc = part.function_call
                calls.append(ToolCall(id=fc.id or f"call_{i}", name=fc.name, args=dict(fc.args or {})))
            elif part.text and not getattr(part, "thought", False):
                texts.append(part.text)
        text = "".join(texts).strip()
        if not text and not calls:
            return None
        return LLMResponse(text=text, tool_calls=calls, model=model, raw=content)

    # ----- call -------------------------------------------------------------------------

    def generate(self, system_prompt: str, history: list[Turn], tools: list[ToolSpec] | None = None) -> LLMResponse:
        from google.genai import errors as genai_errors

        contents = self._contents(history)
        config = self._config(system_prompt, tools)

        # Inside one agent run, stay on the model that produced the earlier tool calls:
        # thought signatures are model-specific.
        models = list(self._models)
        used = next((t.model for t in reversed(history) if isinstance(t, LLMResponse) and t.model), None)
        if used in models:
            models.remove(used)
            models.insert(0, used)

        last_error: Exception | None = None
        rate_limited = False
        for model in models:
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
                    parsed = self._parse(response, model)
                    if parsed is not None:
                        if model != self._model:
                            logger.info("Gemini answered with fallback model=%s", model)
                        return parsed
                    logger.warning("Gemini returned an empty response model=%s", model)
                    last_error = None
                    break

        if rate_limited:
            raise AIRateLimitedError() from last_error
        raise AIServiceUnavailableError() from last_error


class MockLLMClient:
    """Deterministic offline provider. Never used in production (see Settings).

    Without tools it echoes the customer. With tools it picks one by keyword, then
    reports the tool output verbatim, so tests can check the whole agent loop offline.
    """

    name = "mock"

    HANDOVER = re.compile(r"\b(human|person|agent|staff|someone real)\b", re.I)
    DOCS = re.compile(r"\b(policy|policies|warranty|document|brochure|faq|terms|hours|finance|return)\b", re.I)
    CARS = re.compile(r"\b(car|cars|vehicle|vehicles|price|available|stock|suv|sedan|hatchback|budget|automatic|manual)\b", re.I)

    def generate(self, system_prompt: str, history: list[Turn], tools: list[ToolSpec] | None = None) -> LLMResponse:
        if history and isinstance(history[-1], ToolResult):
            results = []
            for turn in reversed(history):
                if not isinstance(turn, ToolResult):
                    break
                results.append(f"{turn.name} -> {json.dumps(turn.result, default=str)[:600]}")
            return LLMResponse(text="[mock assistant] " + " | ".join(reversed(results)), model="mock")

        last_user = next((t.content for t in reversed(history) if isinstance(t, ChatTurn) and t.role == "user"), "")
        names = {t.name for t in tools or []}
        call = None
        if "request_human_handover" in names and self.HANDOVER.search(last_user):
            call = ToolCall("mock_1", "request_human_handover", {"reason": last_user[:200]})
        elif "search_knowledge_base" in names and self.DOCS.search(last_user):
            call = ToolCall("mock_1", "search_knowledge_base", {"query": last_user[:300]})
        elif "search_cars" in names and self.CARS.search(last_user):
            call = ToolCall("mock_1", "search_cars", {"query": last_user[:200]})
        if call:
            return LLMResponse(tool_calls=[call], model="mock")

        turns = sum(1 for t in history if isinstance(t, ChatTurn) and t.role == "user")
        return LLMResponse(text=f"[mock assistant] You said: \"{last_user}\" (message {turns} in this conversation).", model="mock")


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

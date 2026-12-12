"""Embedding service (RAG). Gemini in real environments; a deterministic hashing mock offline."""

import hashlib
import logging
import math
import re
import time
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings
from app.core.errors import AIRateLimitedError, AIServiceUnavailableError
from app.services.llm import backoff_delay

logger = logging.getLogger(__name__)


def normalise(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector))
    return [v / norm for v in vector] if norm else vector


class EmbeddingClient(Protocol):
    name: str
    dimensions: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class GeminiEmbeddingClient:
    """gemini-embedding-001: one vector per input; vectors below 3072 dimensions must be
    re-normalised (checked live on 2026-12-11)."""

    name = "gemini"
    BATCH = 50
    RETRYABLE = {429, 500, 502, 503, 504}

    def __init__(self, api_key: str, model: str, dimensions: int, timeout_seconds: float = 30.0,
                 attempts: int = 4, backoff_seconds: float = 2.0):
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        self.dimensions = dimensions
        self._attempts = attempts
        self._backoff = backoff_seconds
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)))

    def _embed(self, texts: list[str], task_type: str, attempts: int | None = None) -> list[list[float]]:
        from google.genai import errors as genai_errors

        config = self._types.EmbedContentConfig(task_type=task_type, output_dimensionality=self.dimensions)
        last_status = None
        attempts = attempts or self._attempts
        for attempt in range(1, attempts + 1):
            try:
                result = self._client.models.embed_content(model=self._model, contents=texts, config=config)
            except genai_errors.APIError as exc:
                last_status = getattr(exc, "code", None)
                logger.warning("Gemini embedding error status=%s attempt=%s", last_status, attempt)
                if last_status in self.RETRYABLE and attempt < attempts:
                    time.sleep(backoff_delay(self._backoff, attempt))
                    continue
                if last_status == 429:
                    raise AIRateLimitedError() from exc
                raise AIServiceUnavailableError("The embedding service is unavailable.") from exc
            except Exception as exc:
                logger.warning("Gemini embedding request failed: %s attempt=%s", type(exc).__name__, attempt)
                if attempt < attempts:
                    time.sleep(backoff_delay(self._backoff, attempt))
                    continue
                raise AIServiceUnavailableError("The embedding service is unavailable.") from exc
            vectors = [normalise(list(e.values)) for e in (result.embeddings or [])]
            if len(vectors) != len(texts) or any(len(v) != self.dimensions for v in vectors):
                raise AIServiceUnavailableError("The embedding service returned an unexpected result.")
            return vectors
        raise AIServiceUnavailableError("The embedding service is unavailable.")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH):
            out.extend(self._embed(texts[start:start + self.BATCH], "RETRIEVAL_DOCUMENT"))
        return out

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY", attempts=2)[0]  # a customer is waiting


class MockEmbeddingClient:
    """Bag-of-words hashing embedding: texts sharing words are similar. Offline tests only."""

    name = "mock"

    def __init__(self, dimensions: int = 768):
        self.dimensions = dimensions

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dimensions
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            if len(token) < 3:
                continue
            index = int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dimensions
            vec[index] += 1.0
        return normalise(vec)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


@lru_cache
def get_embedding_client() -> EmbeddingClient:
    settings = get_settings()
    if settings.embedding_provider == "mock":
        return MockEmbeddingClient(settings.embedding_dimensions)
    if not settings.gemini_api_key:
        raise AIServiceUnavailableError("The knowledge base is not configured yet (missing Gemini API key).")
    return GeminiEmbeddingClient(settings.gemini_api_key, settings.embedding_model, settings.embedding_dimensions)

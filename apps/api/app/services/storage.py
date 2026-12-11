"""Supabase Storage client (private knowledge-base bucket).

Requests are made with the signed-in admin's own JWT, so Storage RLS (only
`public.is_admin()` may read/write the bucket) is enforced by Supabase itself and the
backend never needs the service-role key.
"""

import logging
from functools import lru_cache
from typing import Protocol
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.core.errors import ExternalServiceError, ServiceNotConfiguredError

logger = logging.getLogger(__name__)


class StorageClient(Protocol):
    def upload(self, path: str, data: bytes, content_type: str, access_token: str) -> None: ...

    def download(self, path: str, access_token: str) -> bytes: ...

    def delete(self, path: str, access_token: str) -> None: ...


class SupabaseStorage:
    def __init__(self, base_url: str, publishable_key: str, bucket: str, timeout: float = 60.0):
        self._base = f"{base_url}/storage/v1"
        self._key = publishable_key
        self._bucket = bucket
        self._timeout = timeout

    def _headers(self, token: str) -> dict:
        return {"apikey": self._key, "Authorization": f"Bearer {token}"}

    def _object_url(self, path: str, prefix: str = "object") -> str:
        return f"{self._base}/{prefix}/{self._bucket}/{quote(path)}"

    def _check(self, response: httpx.Response, action: str) -> None:
        if response.status_code >= 400:
            # Body may describe the policy failure; log status only plus a short code.
            logger.error("Supabase Storage %s failed status=%s", action, response.status_code)
            raise ExternalServiceError(f"File storage {action} failed (status {response.status_code}).")

    def upload(self, path: str, data: bytes, content_type: str, access_token: str) -> None:
        try:
            response = httpx.post(
                self._object_url(path),
                content=data,
                headers={**self._headers(access_token), "Content-Type": content_type, "x-upsert": "false"},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError("File storage is unreachable.") from exc
        self._check(response, "upload")

    def download(self, path: str, access_token: str) -> bytes:
        try:
            response = httpx.get(self._object_url(path, "object/authenticated"), headers=self._headers(access_token),
                                 timeout=self._timeout)
        except httpx.HTTPError as exc:
            raise ExternalServiceError("File storage is unreachable.") from exc
        self._check(response, "download")
        return response.content

    def delete(self, path: str, access_token: str) -> None:
        try:
            response = httpx.request(
                "DELETE", f"{self._base}/object/{self._bucket}", json={"prefixes": [path]},
                headers=self._headers(access_token), timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError("File storage is unreachable.") from exc
        self._check(response, "delete")


@lru_cache
def get_storage() -> StorageClient:
    settings = get_settings()
    if not settings.supabase_base_url or not settings.supabase_publishable_key:
        raise ServiceNotConfiguredError("File storage is not configured (SUPABASE_URL / SUPABASE_PUBLISHABLE_KEY).")
    return SupabaseStorage(settings.supabase_base_url, settings.supabase_publishable_key, settings.storage_bucket)

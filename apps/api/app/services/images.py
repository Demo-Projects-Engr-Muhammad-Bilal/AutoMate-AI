"""Vehicle image uploads to Cloudinary (signed, server-side).

The admin's browser sends the file to this backend; the backend checks it and uploads it
to Cloudinary with a signed request. The API secret never leaves the server.
Configure with CLOUDINARY_URL=cloudinary://<api_key>:<api_secret>@<cloud_name>
(or the three CLOUDINARY_CLOUD_NAME / CLOUDINARY_API_KEY / CLOUDINARY_API_SECRET variables).
"""

import hashlib
import logging
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol
from urllib.parse import unquote, urlparse

import httpx

from app.core.config import get_settings
from app.core.errors import BadRequestError, ExternalServiceError, ServiceNotConfiguredError

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 5 * 1024 * 1024
FOLDER = "automate-ai/vehicles"

# Magic bytes -> content type. Only these formats are accepted.
_SIGNATURES = [
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
]


def detect_image_type(data: bytes) -> str | None:
    for magic, kind in _SIGNATURES:
        if data.startswith(magic):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_image(data: bytes) -> str:
    if not data:
        raise BadRequestError("The image file is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise BadRequestError("Images must be 5 MB or smaller.")
    kind = detect_image_type(data)
    if kind is None:
        raise BadRequestError("Only JPEG, PNG or WebP images can be uploaded.")
    return kind


@dataclass(frozen=True)
class CloudinaryConfig:
    cloud_name: str
    api_key: str
    api_secret: str


def parse_cloudinary_url(url: str) -> CloudinaryConfig:
    parsed = urlparse(url.strip())
    if parsed.scheme != "cloudinary" or not parsed.hostname or not parsed.username or not parsed.password:
        raise ServiceNotConfiguredError("CLOUDINARY_URL must look like cloudinary://<api_key>:<api_secret>@<cloud_name>.")
    return CloudinaryConfig(parsed.hostname, unquote(parsed.username), unquote(parsed.password))


def sign(params: dict, api_secret: str) -> str:
    """Cloudinary signature: SHA-1 of the sorted 'k=v&k=v' params followed by the secret."""
    payload = "&".join(f"{k}={params[k]}" for k in sorted(params) if params[k] not in (None, ""))
    return hashlib.sha1((payload + api_secret).encode()).hexdigest()


class ImageStore(Protocol):
    def upload(self, data: bytes, content_type: str) -> str: ...


class CloudinaryStore:
    def __init__(self, config: CloudinaryConfig, timeout: float = 60.0):
        self._config = config
        self._timeout = timeout

    def upload(self, data: bytes, content_type: str) -> str:
        params = {"folder": FOLDER, "timestamp": int(time.time())}
        form = {**{k: str(v) for k, v in params.items()}, "api_key": self._config.api_key,
                "signature": sign(params, self._config.api_secret)}
        url = f"https://api.cloudinary.com/v1_1/{self._config.cloud_name}/image/upload"
        try:
            response = httpx.post(url, data=form, files={"file": ("vehicle", data, content_type)}, timeout=self._timeout)
        except httpx.HTTPError as exc:
            raise ExternalServiceError("Cloudinary is unreachable. Please try again.") from exc
        if response.status_code >= 300:
            # Log status only; never the request (it carries the signature).
            logger.error("Cloudinary upload failed status=%s", response.status_code)
            if response.status_code in (401, 403):
                raise ServiceNotConfiguredError("Cloudinary rejected the credentials. Check CLOUDINARY_URL on the server.")
            raise ExternalServiceError("Cloudinary could not store the image. Please try again.")
        secure_url = response.json().get("secure_url")
        if not secure_url or not str(secure_url).startswith("https://"):
            raise ExternalServiceError("Cloudinary returned an unexpected response.")
        return secure_url


def cloudinary_config() -> CloudinaryConfig | None:
    s = get_settings()
    if s.cloudinary_url:
        return parse_cloudinary_url(s.cloudinary_url)
    if s.cloudinary_cloud_name and s.cloudinary_api_key and s.cloudinary_api_secret:
        return CloudinaryConfig(s.cloudinary_cloud_name, s.cloudinary_api_key, s.cloudinary_api_secret)
    return None


@lru_cache
def get_image_store() -> ImageStore:
    config = cloudinary_config()
    if config is None:
        raise ServiceNotConfiguredError("Image uploads are not configured (CLOUDINARY_URL).")
    return CloudinaryStore(config)

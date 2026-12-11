"""Structured message attachments (vehicle photo galleries) and plain-text previews.

Images are only ever taken from a vehicle's stored image list (never from model
output) and are re-validated whenever a message is read: HTTPS Cloudinary URLs only.
"""

import re
from urllib.parse import urlparse

MAX_IMAGES = 12
ALLOWED_IMAGE_HOSTS = {"res.cloudinary.com"}


def is_safe_image_url(url: object) -> bool:
    if not isinstance(url, str) or len(url) > 1000:
        return False
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_IMAGE_HOSTS and not parsed.username


def vehicle_gallery(title: str, urls: list[str]) -> dict | None:
    images = [{"url": u, "alt": f"{title} - Photo {i}"}
              for i, u in enumerate((u for u in urls if is_safe_image_url(u)), 1)][:MAX_IMAGES]
    return {"type": "vehicle_gallery", "title": title, "images": images} if images else None


def safe_attachments(raw: object) -> list[dict]:
    out = []
    if not isinstance(raw, list):
        return out
    for item in raw[:5]:
        if not isinstance(item, dict) or item.get("type") != "vehicle_gallery":
            continue
        title = str(item.get("title") or "Vehicle")[:120]
        images = [{"url": im["url"], "alt": str(im.get("alt") or title)[:160]}
                  for im in (item.get("images") or [])
                  if isinstance(im, dict) and is_safe_image_url(im.get("url"))][:MAX_IMAGES]
        if images:
            out.append({"type": "vehicle_gallery", "title": title, "images": images})
    return out


_IMAGE_LINK = re.compile(r"!?\[([^\]]*)\]\(\s*https?://res\.cloudinary\.com/[^)\s]*\s*\)")
_BARE_IMAGE_URL = re.compile(r"https?://res\.cloudinary\.com/\S+")


def strip_image_urls(text: str) -> str:
    """Drop raw photo links the model may still write; photos are shown as attachments."""
    text = _IMAGE_LINK.sub("", text)
    text = _BARE_IMAGE_URL.sub("", text)
    lines = [ln for ln in text.splitlines() if ln.strip() not in {"*", "-", "+"} and not re.fullmatch(r"\s*\d+\.\s*", ln)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def markdown_to_plain(text: str) -> str:
    """Plain-text preview of a Markdown message (admin list)."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)           # links/images -> label
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)         # headings
    text = re.sub(r"^\s*(?:[*+-]|\d+\.)\s+", "", text, flags=re.M)     # list markers
    text = re.sub(r"^\s*>\s?", "", text, flags=re.M)                  # quotes
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)                   # bold
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)  # italic *
    text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"\1", text)  # italic _
    text = re.sub(r"`([^`]*)`", r"\1", text)
    return " ".join(text.split())


_LEGACY_URL = re.compile(r"https://res\.cloudinary\.com/[^)\s\]]+")


def legacy_photo_attachments(content: str, meta: dict) -> list[dict]:
    """Messages saved before photo attachments existed carry Cloudinary links in their text.
    Turn those links into a gallery when the message is read (the stored row is not changed)."""
    urls = list(dict.fromkeys(u for u in _LEGACY_URL.findall(content or "") if is_safe_image_url(u)))
    if not urls:
        return []
    refs = list((meta.get("vehicle_refs") or {}).values())
    title = refs[0] if len(refs) == 1 else "Vehicle photos"
    gallery = vehicle_gallery(str(title), urls)
    return [gallery] if gallery else []

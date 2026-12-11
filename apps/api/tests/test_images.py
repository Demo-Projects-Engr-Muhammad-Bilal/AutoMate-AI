"""Vehicle image uploads (Cloudinary is faked; signing is checked against Cloudinary's algorithm)."""

import hashlib

import httpx
import pytest

from app.core.errors import ServiceNotConfiguredError
from app.services import images
from app.services.images import CloudinaryStore, get_image_store, parse_cloudinary_url, sign

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 32
CDN = "https://res.cloudinary.com/demo/image/upload/v1/automate-ai/vehicles/abc.png"


class FakeStore:
    def __init__(self):
        self.uploads = []

    def upload(self, data, content_type):
        self.uploads.append(content_type)
        return CDN


@pytest.fixture
def store(app):
    fake = FakeStore()
    app.dependency_overrides[get_image_store] = lambda: fake
    return fake


def _post(client, headers, data, name="car.png"):
    return client.post("/api/admin/vehicles/images", files={"file": (name, data, "image/png")}, headers=headers)


def test_admin_uploads_image_and_gets_cloudinary_url(client, admin_headers, store):
    for data, kind in ((PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")):
        res = _post(client, admin_headers, data)
        assert res.status_code == 201 and res.json() == {"url": CDN}
    assert store.uploads == ["image/png", "image/jpeg", "image/webp"]


def test_image_upload_requires_admin(client, store):
    assert _post(client, {}, PNG).status_code == 401
    assert store.uploads == []


def test_image_validation(client, admin_headers, store):
    assert _post(client, admin_headers, b"").status_code == 400
    assert _post(client, admin_headers, b"<svg onload=alert(1)>", "x.svg").status_code == 400  # content, not name, decides
    assert _post(client, admin_headers, b"%PDF-1.4", "car.png").status_code == 400
    assert _post(client, admin_headers, PNG + b"\x00" * (5 * 1024 * 1024)).status_code == 400
    assert store.uploads == []


def test_vehicle_images_must_be_cloudinary_urls(client, admin_headers, make_vehicle):
    car = make_vehicle(images=[CDN])
    assert car["images"] == [CDN]
    from tests.conftest import VEHICLE

    bad = client.post("/api/admin/vehicles", json={**VEHICLE, "images": ["https://evil.example/x.png"]}, headers=admin_headers)
    assert bad.status_code == 422
    assert client.patch(f"/api/admin/vehicles/{car['id']}", json={"images": ["http://res.cloudinary.com/x.png"]},
                        headers=admin_headers).status_code == 422


def test_signature_matches_cloudinary_algorithm():
    # Example from Cloudinary's authentication-signatures documentation.
    params = {"eager": "w_400,h_300,c_pad|w_260,h_200,c_crop", "public_id": "sample_image", "timestamp": 1315060510}
    expected = hashlib.sha1(
        b"eager=w_400,h_300,c_pad|w_260,h_200,c_crop&public_id=sample_image&timestamp=1315060510abcd"
    ).hexdigest()
    assert sign(params, "abcd") == expected


def test_cloudinary_url_parsing():
    cfg = parse_cloudinary_url(" cloudinary://123456:s3cr%2Fet@my-cloud ")
    assert (cfg.cloud_name, cfg.api_key, cfg.api_secret) == ("my-cloud", "123456", "s3cr/et")
    with pytest.raises(ServiceNotConfiguredError):
        parse_cloudinary_url("https://my-cloud")


def test_store_sends_signed_request_without_secret(monkeypatch):
    sent = {}

    class Resp:
        status_code = 200

        def json(self):
            return {"secure_url": CDN}

    def fake_post(url, data=None, files=None, timeout=None):
        sent.update(url=url, data=data)
        return Resp()

    monkeypatch.setattr(httpx, "post", fake_post)
    store = CloudinaryStore(parse_cloudinary_url("cloudinary://key1:topsecret@cloud1"))
    assert store.upload(PNG, "image/png") == CDN
    assert sent["url"] == "https://api.cloudinary.com/v1_1/cloud1/image/upload"
    assert sent["data"]["api_key"] == "key1" and sent["data"]["folder"] == "automate-ai/vehicles"
    assert "topsecret" not in str(sent["data"])
    assert sent["data"]["signature"] == sign({"folder": "automate-ai/vehicles", "timestamp": sent["data"]["timestamp"]}, "topsecret")


def test_store_maps_rejected_credentials(monkeypatch):
    class Resp:
        status_code = 401

    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp())
    with pytest.raises(ServiceNotConfiguredError):
        CloudinaryStore(parse_cloudinary_url("cloudinary://k:s@c")).upload(PNG, "image/png")


def test_upload_reports_missing_configuration(client, admin_headers, monkeypatch):
    monkeypatch.setattr(images, "cloudinary_config", lambda: None)
    get_image_store.cache_clear()
    res = _post(client, admin_headers, PNG)
    assert res.status_code == 503 and "not configured" in res.json()["error"]["message"]
    get_image_store.cache_clear()

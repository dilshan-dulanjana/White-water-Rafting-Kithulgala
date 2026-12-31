"""Photo storage adapters: where files may live, and how Cloudinary requests are signed."""

import hashlib
from urllib.parse import parse_qs

import httpx
import pytest

from app.adapters.media import cloudinary, local
from app.core.config import settings

NAME = "0123456789abcdef" * 2 + ".webp"


def test_generated_name_resolves_inside_the_upload_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_LOCAL_DIR", str(tmp_path))
    assert local.local_path(NAME) == tmp_path.resolve() / NAME


@pytest.mark.parametrize("name", ["../" + NAME, "/etc/passwd", NAME + "\n", NAME.upper(), "", "a.webp"])
def test_other_names_never_resolve(name):
    assert local.local_path(name) is None


def test_link_out_of_the_upload_folder_is_refused(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    secret = tmp_path / "secret"
    secret.write_text("private")
    (uploads / NAME).symlink_to(secret)
    monkeypatch.setattr(settings, "MEDIA_LOCAL_DIR", str(uploads))
    assert local.local_path(NAME) is None


async def test_cloudinary_requests_are_signed_with_sha256(monkeypatch):
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", "demo")
    monkeypatch.setattr(settings, "CLOUDINARY_API_KEY", "key")
    monkeypatch.setattr(settings, "CLOUDINARY_API_SECRET", "abcd")
    monkeypatch.setattr(cloudinary.time, "time", lambda: 1315060510)
    sent: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"result": "ok"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        cloudinary.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(reply), **kw)
    )
    await cloudinary.CloudinaryMediaAdapter().delete("kithulgala/gallery/one")

    form = {k: v[0] for k, v in parse_qs(sent[0].content.decode()).items()}
    expected = hashlib.sha256(b"public_id=kithulgala/gallery/one&timestamp=1315060510abcd").hexdigest()
    assert sent[0].url.path == "/v1_1/demo/image/destroy"
    assert form == {
        "public_id": "kithulgala/gallery/one",
        "timestamp": "1315060510",
        "api_key": "key",
        "signature": expected,
    }

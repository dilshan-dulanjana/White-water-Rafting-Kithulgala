import io

import pytest
from PIL import Image

from app.modules.activities.models import Activity
from app.modules.content.models import PageSection
from app.modules.packages.models import Package
from app.modules.settings.models import SiteSettings
from app.scripts.seed import seed
from app.tests.helpers import trip_day

BAD_URLS = ["javascript:alert(1)", "data:text/html,x", "//evil.example", "/\\evil.example", 'https://a"onerror=x']


def event(**changes) -> dict:
    base = {"title": "New Year", "start_date": trip_day(1), "end_date": trip_day(5), "discount_value": 10}
    return {**base, "promo_code": "ny10", **changes}


async def test_landing_text_is_editable_and_validated(admin, anon):
    sections = (await anon.get("/content/sections")).json()
    hero = {**sections["hero"], "title": "Come rafting"}
    assert (await admin.put("/admin/content/sections/hero", json=hero)).status_code == 200
    assert (await anon.get("/content/sections")).json()["hero"]["title"] == "Come rafting"
    assert (await admin.put("/admin/content/sections/nope", json={})).status_code == 404


@pytest.mark.parametrize("url", BAD_URLS)
async def test_dangerous_links_are_refused(admin, url):
    assert (await admin.put("/admin/content/sections/hero", json={"primary_cta_href": url})).status_code == 422
    assert (await admin.put("/admin/settings", json={"facebook_url": url})).status_code == 422
    assert (await admin.post("/admin/events", json=event(banner=url))).status_code == 422


async def test_sections_from_the_first_version_still_load(anon):
    await PageSection(
        key="hero", data={"title_line1": "Ride", "title_highlight": "the", "title_line3": "river"}
    ).insert()
    await PageSection(key="faq", data={"title": "Asked", "highlight": "Questions"}).insert()
    await PageSection(key="about", data={"features": "broken"}).insert()
    body = (await anon.get("/content/sections")).json()
    assert body["hero"]["title"] == "Ride the river"
    assert body["faq"]["title"] == "Asked Questions"
    assert body["about"]["features"]


async def test_rich_text_is_sanitised(admin, anon):
    html = '<p>Hi</p><script>alert(1)</script><img src=x onerror="alert(1)">'
    post = {"title": "Trip notes", "content_html": html, "status": "PUBLISHED"}
    slug = (await admin.post("/admin/content/posts", json=post)).json()["slug"]
    saved = (await anon.get(f"/content/posts/{slug}")).json()["content_html"]
    assert "<p>Hi</p>" in saved and "script" not in saved and "onerror" not in saved


async def test_drafts_stay_private(admin, anon):
    await admin.post("/admin/content/posts", json={"title": "Secret draft"})
    await admin.post("/admin/packages", json={"title": "Secret package"})
    assert (await anon.get("/content/posts")).json() == []
    assert (await anon.get("/content/posts/secret-draft")).status_code == 404
    assert (await anon.get("/packages")).json() == []
    assert (await anon.get("/packages/secret-package")).status_code == 404


async def test_staff_cannot_rewrite_or_fake_verified_reviews(admin):
    body = {"customer_name": "Ann", "comment": "Lovely", "is_verified": True}
    review = (await admin.post("/admin/content/reviews", json=body)).json()
    assert review["is_verified"] is False
    changed = await admin.patch(
        f"/admin/content/reviews/{review['id']}", json={"is_featured": True, "comment": "Best ever"}
    )
    assert changed.json()["comment"] == "Lovely"


async def test_package_crud(admin, anon):
    price = {"audience": "FOREIGN", "age_group": "ADULT", "amount": 3500, "currency": "LKR"}
    body = {"title": "Sunset Run", "status": "PUBLISHED", "pricing": [price]}
    created = (await admin.post("/admin/packages", json=body)).json()
    assert created["slug"] == "sunset-run"
    assert created["pricing"][0]["currency"] == "USD"  # follows the audience, not the client
    assert (await admin.post("/admin/packages", json=body)).status_code == 409
    assert (
        await admin.post("/admin/packages", json={**body, "slug": "x", "pricing": [price, price]})
    ).status_code == 422
    url = f"/admin/packages/{created['id']}"
    assert (await admin.patch(url, json={"summary": "Golden light"})).json()["summary"] == "Golden light"
    assert (await anon.get("/packages/sunset-run")).json()["title"] == "Sunset Run"
    assert (await admin.delete(url)).status_code == 204
    assert (await admin.get(url)).status_code == 404


async def test_activity_crud(admin, anon):
    body = {"name": "Canyoning", "price_local": 350000, "price_foreign": 2800}
    created = (await admin.post("/admin/activities", json=body)).json()
    url = f"/admin/activities/{created['id']}"
    assert (await admin.post("/admin/activities", json={**body, "name": "Free", "price_local": 0})).status_code == 422
    assert len((await anon.get("/activities")).json()) == 1
    await admin.patch(url, json={"is_active": False})
    assert (await anon.get("/activities")).json() == []
    assert (await admin.delete(url)).status_code == 204


async def test_event_rules(admin, anon):
    assert (await admin.post("/admin/events", json=event(end_date=trip_day(0)))).status_code == 422
    assert (await admin.post("/admin/events", json=event(discount_value=120))).status_code == 422
    created = (await admin.post("/admin/events", json=event())).json()
    assert created["promo_code"] == "NY10"
    assert (await admin.post("/admin/events", json=event(title="Copy"))).status_code == 409
    url = f"/admin/events/{created['id']}"
    assert (await admin.patch(url, json={"end_date": trip_day(-3)})).status_code == 422
    assert len((await anon.get("/events")).json()) == 1
    await admin.patch(url, json={"show_on_home": False})
    assert (await anon.get("/events")).json() == []
    assert (await admin.delete(url)).status_code == 204


async def test_faq_and_video_crud(admin, anon):
    faq = (await admin.post("/admin/content/faqs", json={"question": "Can I swim?", "answer": "Yes"})).json()
    await admin.patch(f"/admin/content/faqs/{faq['id']}", json={"is_active": False})
    assert (await anon.get("/content/faqs")).json() == []
    assert (await admin.delete(f"/admin/content/faqs/{faq['id']}")).status_code == 204

    video = {"title": "On the river", "youtube_url": "https://youtu.be/dQw4w9WgXcQ?t=5"}
    created = (await admin.post("/admin/videos", json=video)).json()
    assert created["youtube_id"] == "dQw4w9WgXcQ"
    bad = {**video, "youtube_url": "https://evil.example/v=dQw4w9WgXcQ"}
    assert (await admin.post("/admin/videos", json=bad)).status_code == 422
    assert (await admin.delete(f"/admin/videos/{created['id']}")).status_code == 204


async def test_settings_and_blocked_days(admin, anon):
    res = await admin.put("/admin/settings", json={"time_slots": ["14:00", "08:00", "08:00"], "phone_number": "077"})
    assert res.json()["time_slots"] == ["08:00", "14:00"]
    assert (await admin.put("/admin/settings", json={"time_slots": []})).status_code == 422
    assert (await admin.put("/admin/settings", json={"fx_rates": {"USD": 0}})).status_code == 422
    assert (await anon.get("/settings")).json()["phone_number"] == "077"

    blocked = await admin.post(
        "/admin/availability/blocked", json={"date": trip_day(), "slot": "ALL", "reason": "Flood"}
    )
    assert blocked.status_code == 201
    days = (await anon.get("/availability/calendar", params={"month": trip_day()[:7]})).json()["days"]
    day = next(d for d in days if d["date"] == trip_day())
    assert day["fully_booked"] and "Flood" not in str(day)
    assert (await admin.delete(f"/admin/availability/blocked/{blocked.json()['id']}")).status_code == 204


# ── Photos ────────────────────────────────────────────────────────────────────
def photo(size=(3000, 1000), fmt="JPEG") -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"
    out = io.BytesIO()
    Image.new("RGB", size, "green").save(out, fmt, exif=exif)
    return out.getvalue()


async def upload(api, content: bytes, **data):
    return await api.post("/admin/media", files={"file": ("a.jpg", content, "image/jpeg")}, data=data)


async def test_upload_is_reencoded_served_and_deleted(admin, anon):
    res = await upload(admin, photo(), folder="gallery", alt="River")
    assert res.status_code == 201, res.text
    item = res.json()
    assert (item["width"], item["height"]) == (2400, 800)
    served = await anon.http.get(item["url"])
    assert served.headers["content-type"] == "image/webp" and b"SecretCameraMaker" not in served.content
    assert (await anon.get("/media")).json()[0]["alt"] == "River"
    assert (await admin.patch(f"/admin/media/{item['id']}", json={"alt": "Rapid"})).json()["alt"] == "Rapid"
    assert (await admin.delete(f"/admin/media/{item['id']}")).status_code == 204
    assert (await anon.http.get(item["url"])).status_code == 404


@pytest.mark.parametrize("content", [b"<svg onload=alert(1)>", b"<?php evil", b""], ids=["svg", "php", "empty"])
async def test_non_photos_are_refused(admin, content):
    assert (await upload(admin, content)).status_code in (400, 422)


async def test_upload_limits(admin):
    assert (await upload(admin, b"x" * (10 * 1024 * 1024 + 1))).status_code == 413
    assert (await upload(admin, b"x" * (13 * 1024 * 1024))).status_code == 413
    assert (await upload(admin, photo((10, 10)), folder="../../etc")).status_code == 422


@pytest.mark.parametrize("name", ["..%2f..%2fetc%2fpasswd", "a.webp", "%2e%2e/main.py"])
async def test_uploads_path_cannot_escape(anon, name):
    assert (await anon.http.get(f"/uploads/{name}")).status_code == 404


# ── Starter content ───────────────────────────────────────────────────────────
async def test_seed_runs_once_and_never_brings_back_deleted_items():
    assert await seed() == ["Activity", "Package", "Faq", "Media"]
    await Package.find_all().delete()
    assert await seed() == []
    assert await Package.count() == 0


async def test_seed_leaves_existing_content_alone(activity):
    await seed()
    assert await Activity.count() == 1
    assert (await SiteSettings.find_one()).seed_version == 1

#!/usr/bin/env python3
"""Unit + integration tests for the Kitwright Flask app.

Run:  python3 -m unittest discover -s tests -v
      (or: python3 tests/test_app.py)

Uses Flask's test client, so no server is started and no files are written.
"""
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("LICENSE_SECRET", "unit-test-secret")
os.environ.setdefault("RATEKIT_DEV_MODE", "1")

import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402

import licensing  # noqa: E402
import app as appmod  # noqa: E402
from estimator import engagement_factor, estimate_rates, platform_key, round10  # noqa: E402
from kit import normalize_kit, sample_kit, sample_kit_with_photo, totals, compact, money, initials  # noqa: E402
from themes import THEMES, theme_public_list  # noqa: E402

SAMPLE = normalize_kit(sample_kit_with_photo())


def blank_json():
    return {"profile": {}, "platforms": [], "audience": {}, "rates": [], "packages": [], "brands": [], "testimonial": {}}


class _FakeResp:
    def __init__(self, payload):
        import json as _json
        self._body = _json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        appmod.app.config["TESTING"] = True
        cls.c = appmod.app.test_client()
        cfg = cls.c.get("/api/config").get_json()
        cls.config = cfg

    def activate(self, key):
        r = self.c.post("/api/license/activate", json={"key": key})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()


class PagesAndHeaders(Base):
    def test_pages_render(self):
        for path, marker in [("/", "Win the deal"), ("/app", 'id="preview-img"')]:
            r = self.c.get(path)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.mimetype, "text/html")
            self.assertIn(marker.encode(), r.data)
            self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertIn("script-src 'self'", r.headers.get("Content-Security-Policy", ""))
            self.assertEqual(r.headers.get("Cache-Control"), "no-cache")

    def test_static_assets(self):
        for path in ["/static/css/site.css", "/static/js/app.js", "/static/js/core.js", "/static/js/ui.js",
                     "/static/js/landing.js", "/static/fonts/Inter-Regular.ttf", "/static/fonts/InstrumentSerif-Regular.ttf",
                     "/static/img/sample-cover.jpg", "/static/img/theme-mint.jpg", "/static/img/favicon.svg"]:
            r = self.c.get(path)
            self.assertEqual(r.status_code, 200, path)
        r = self.c.get("/static/fonts/Inter-Regular.ttf")
        self.assertEqual(r.mimetype, "font/ttf")

    def test_sample_pdfs_served(self):
        for theme in THEMES:
            r = self.c.get(f"/samples/sample-media-kit-{theme}.pdf")
            self.assertEqual(r.status_code, 200, theme)
            self.assertEqual(r.mimetype, "application/pdf")
            self.assertTrue(r.data.startswith(b"%PDF"))
        r = self.c.get("/samples/sample-media-kit-free-preview.pdf")
        self.assertEqual(r.status_code, 200)
        # path traversal / arbitrary files are refused
        for bad in ["../app.py", "sample-kit.json", "sample-portrait.jpg", "..%2Fapp.py"]:
            r = self.c.get("/samples/" + bad)
            self.assertEqual(r.status_code, 404, bad)

    def test_robots_and_favicon(self):
        r = self.c.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Allow: /", r.data)
        r = self.c.get("/favicon.ico")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "image/svg+xml")

    def test_api_errors_are_json(self):
        r = self.c.get("/api/does-not-exist")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"], "not_found")
        r = self.c.get("/api/render")
        self.assertEqual(r.status_code, 405)
        self.assertEqual(r.get_json()["error"], "method_not_allowed")
        r = self.c.get("/definitely-not-a-page")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.mimetype, "text/html")


class ConfigAndSample(Base):
    def test_config(self):
        cfg = self.config
        self.assertEqual(cfg["prices"]["monthly"], 9)
        self.assertEqual(cfg["prices"]["lifetime"], 19)
        self.assertEqual([t["id"] for t in cfg["themes"]], ["editorial", "midnight", "blush", "mint"])
        self.assertEqual([t["pro"] for t in cfg["themes"]], [False, True, True, True])
        self.assertTrue(cfg["dev_mode"])
        self.assertTrue(cfg["demo_license_key"].startswith("RK-"))
        # the demo key is a valid lifetime key
        info = licensing.verify_key(cfg["demo_license_key"])
        self.assertEqual(info["plan"], "lifetime")

    def test_sample_kit(self):
        r = self.c.get("/api/sample")
        self.assertEqual(r.status_code, 200)
        kit = r.get_json()["kit"]
        self.assertEqual(kit["profile"]["name"], "Maya Chen")
        self.assertEqual(len(kit["platforms"]), 3)
        self.assertEqual(len(kit["packages"]), 3)
        self.assertTrue(kit["profile"]["photo"].startswith("data:image/jpeg;base64,"))

    def test_health(self):
        r = self.c.get("/api/health")
        self.assertEqual(r.status_code, 200)
        j = r.get_json()
        self.assertTrue(j["ok"])
        self.assertEqual(j["themes"], 4)
        self.assertEqual(j["fonts"], 13)

    def test_default_secret_flag(self):
        old = os.environ.pop("LICENSE_SECRET", None)
        try:
            r = self.c.get("/api/config").get_json()
            self.assertTrue(r["default_secret"])
        finally:
            if old is not None:
                os.environ["LICENSE_SECRET"] = old

    def test_checkout_provider_from_gumroad_url(self):
        keys = ("CHECKOUT_URL_LIFETIME", "CHECKOUT_URL_MONTHLY", "CHECKOUT_PROVIDER")
        old = {k: os.environ.get(k) for k in keys}
        try:
            os.environ["CHECKOUT_URL_LIFETIME"] = "https://enstks.gumroad.com/l/kitwright-pro"
            os.environ.pop("CHECKOUT_URL_MONTHLY", None)
            os.environ.pop("CHECKOUT_PROVIDER", None)
            cfg = self.c.get("/api/config").get_json()
            self.assertEqual(cfg["checkout"]["lifetime"], "https://enstks.gumroad.com/l/kitwright-pro")
            self.assertEqual(cfg["provider"], "Gumroad")
            os.environ["CHECKOUT_PROVIDER"] = "Custom"
            self.assertEqual(self.c.get("/api/config").get_json()["provider"], "Custom")
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class RenderAPI(Base):
    def assert_pdf(self, data, expect_watermark):
        doc = pymupdf.open(stream=data, filetype="pdf")
        self.assertEqual(doc.page_count, 3)
        pages_text = [doc[i].get_text() for i in range(3)]
        for t in pages_text:
            self.assertTrue(len(t.strip()) > 40, "page has text")
        full = "\n".join(pages_text)
        if expect_watermark:
            self.assertIn("remove this watermark with Pro", full)
            self.assertIn("PREVIEWCOPY", pages_text[0].replace(" ", "").replace("\n", ""))
        else:
            self.assertNotIn("remove this watermark with Pro", full)
            self.assertNotIn("PREVIEWCOPY", pages_text[0].replace(" ", "").replace("\n", ""))
        self.assertIn("Maya Chen", pages_text[0])
        for i in range(3):
            rect = doc[i].rect
            self.assertAlmostEqual(rect.width, 612, places=0)
            self.assertAlmostEqual(rect.height, 792, places=0)
        doc.close()

    def test_preview_all_pages(self):
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "preview"})
        self.assertEqual(r.status_code, 200)
        j = r.get_json()
        self.assertEqual(len(j["pages"]), 3)
        self.assertEqual([p["index"] for p in j["pages"]], [0, 1, 2])
        self.assertFalse(j["pro"])
        self.assertEqual(j["theme"]["id"], "editorial")
        for p in j["pages"]:
            self.assertTrue(p["src"].startswith("data:image/jpeg;base64,"))
            img = Image.open(io.BytesIO(__import__("base64").b64decode(p["src"].split(",", 1)[1])))
            self.assertEqual(img.size[0], 731)  # 612pt @ 86dpi
            self.assertLess(len(p["src"]), 400_000)

    def test_preview_single_page(self):
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "preview", "pages": [1]})
        self.assertEqual(r.status_code, 200)
        j = r.get_json()
        self.assertEqual(len(j["pages"]), 1)
        self.assertEqual(j["pages"][0]["index"], 1)
        # out-of-range page indexes are ignored, bad values don't crash
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "preview", "pages": [9, "x"]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.get_json()["pages"]), 3)

    def test_pdf_free_has_watermark(self):
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "pdf"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "application/pdf")
        self.assertIn("attachment; filename=maya-chen-media-kit.pdf", r.headers.get("Content-Disposition", ""))
        self.assertEqual(r.headers.get("X-Kitwright-Pro"), "0")
        self.assert_pdf(r.data, expect_watermark=True)

    def test_pdf_pro_has_no_watermark(self):
        tok = self.activate(self.config["demo_license_key"])["token"]
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "pdf", "token": tok})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Kitwright-Pro"), "1")
        self.assert_pdf(r.data, expect_watermark=False)

    def test_invalid_token_falls_back_to_free(self):
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "pdf", "token": "not.a.token"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Kitwright-Pro"), "0")

    def test_theme_locking_free_vs_pro(self):
        kit = dict(SAMPLE)
        kit["theme"] = "midnight"
        kit["accent"] = "#FF7A59"
        r = self.c.post("/api/render", json={"kit": kit, "format": "preview", "pages": [0]})
        self.assertEqual(r.get_json()["theme"]["id"], "editorial")  # locked theme falls back
        tok = self.activate(self.config["demo_license_key"])["token"]
        r = self.c.post("/api/render", json={"kit": kit, "format": "preview", "pages": [0], "token": tok})
        j = r.get_json()
        self.assertEqual(j["theme"]["id"], "midnight")
        self.assertTrue(j["pro"])
        # each pro theme renders without error
        for theme in ["blush", "mint", "editorial"]:
            k2 = dict(SAMPLE)
            k2["theme"] = theme
            r = self.c.post("/api/render", json={"kit": k2, "format": "preview", "pages": [0], "token": tok})
            self.assertEqual(r.status_code, 200, theme)
            self.assertEqual(r.get_json()["theme"]["id"], theme)

    def test_png_requires_pro(self):
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "png", "page": 0})
        self.assertEqual(r.status_code, 402)
        self.assertEqual(r.get_json()["error"], "pro_required")
        tok = self.activate(self.config["demo_license_key"])["token"]
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "png", "page": 0, "token": tok})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "image/png")
        self.assertIn("page-1.png", r.headers.get("Content-Disposition", ""))
        img = Image.open(io.BytesIO(r.data))
        self.assertEqual(img.size, (1275, 1650))  # 612x792pt @ 150dpi
        # page clamping
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "png", "page": 99, "token": tok})
        self.assertEqual(r.status_code, 200)
        self.assertIn("page-3.png", r.headers.get("Content-Disposition", ""))

    def test_bad_format_and_payload(self):
        r = self.c.post("/api/render", json={"kit": SAMPLE, "format": "docx"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"], "bad_format")
        r = self.c.post("/api/render", json=["not", "a", "dict"])
        self.assertEqual(r.status_code, 400)
        r = self.c.post("/api/render", data="not json", content_type="application/json")
        self.assertEqual(r.status_code, 200)  # silent parse -> empty kit -> blank preview, no crash

    def test_blank_kit_renders(self):
        for fmt in ["preview", "pdf"]:
            r = self.c.post("/api/render", json={"kit": blank_json(), "format": fmt})
            self.assertEqual(r.status_code, 200, fmt)
        r = self.c.post("/api/render", json={"kit": blank_json(), "format": "pdf"})
        doc = pymupdf.open(stream=r.data, filetype="pdf")
        self.assertEqual(doc.page_count, 3)
        text = doc[0].get_text()
        self.assertIn("Your Name", text)
        doc.close()

    def test_hostile_and_maximal_input_renders(self):
        hostile = normalize_kit({
            "profile": {"name": "<script>alert(1)</script> " + "A" * 200, "bio": "word " * 400, "email": "x" * 500,
                        "photo": "data:image/png;base64,AAAA"},
            "platforms": [{"name": "P" * 100, "followers": "1e9", "avgViews": "999999999999", "engagement": "1000"},
                          {"name": "TikTok", "followers": "abc", "engagement": "-5"}] * 3,
            "audience": {"gender": {"women": 150, "men": -3, "other": "x"},
                         "ages": [{"label": "L" * 50, "pct": 80}] * 9,
                         "locations": [{"label": "M" * 90, "pct": 40}] * 9},
            "rates": [{"deliverable": "D" * 200, "description": "d" * 400, "price": "$12,345,678"}] * 12,
            "packages": [{"name": "N" * 90, "price": "1,000", "includes": ["i" * 100] * 9, "note": "n" * 300}] * 5,
            "brands": ["B" * 100] * 30,
            "testimonial": {"quote": "q" * 1000, "author": "a" * 200, "role": "r" * 200},
            "theme": "../../etc/passwd", "accent": "javascript:alert(1)",
        })
        self.assertLessEqual(len(hostile["platforms"]), 4)
        self.assertLessEqual(len(hostile["rates"]), 8)
        self.assertLessEqual(len(hostile["packages"]), 3)
        self.assertLessEqual(len(hostile["brands"]), 12)
        self.assertEqual(hostile["theme"], "../../etc/passwd")  # unknown id; renderer resolves to editorial
        r = self.c.post("/api/render", json={"kit": hostile, "format": "pdf"})
        self.assertEqual(r.status_code, 200)
        doc = pymupdf.open(stream=r.data, filetype="pdf")
        self.assertEqual(doc.page_count, 3)
        # PDF text is inert data (ReportLab escapes PDF syntax); it must draw as plain text and never crash
        self.assertIn("alert(1)", doc[0].get_text())
        doc.close()
        r = self.c.post("/api/render", json={"kit": hostile, "format": "preview"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["theme"]["id"], "editorial")

    def test_oversized_request_rejected_as_json(self):
        big = {"kit": {"profile": {"bio": "x" * (900 * 1024)}}, "format": "preview"}
        body = __import__("json").dumps(big)
        r = self.c.post("/api/render", data=body, content_type="application/json")
        self.assertEqual(r.status_code, 413)
        self.assertEqual(r.get_json()["error"], "too_large")


class EstimateAPI(Base):
    def test_estimate_sample(self):
        r = self.c.post("/api/estimate", json={"kit": SAMPLE})
        self.assertEqual(r.status_code, 200)
        rows = r.get_json()["rows"]
        self.assertEqual(len(rows), 6)
        prices = {row["deliverable"]: row["price"] for row in rows}
        self.assertEqual(prices["Instagram Reel"], 740)
        self.assertEqual(prices["Instagram Carousel"], 450)
        self.assertEqual(prices["Instagram Story Set"], 160)
        self.assertEqual(prices["TikTok Video"], 1110)
        self.assertEqual(prices["YouTube Dedicated Video"], 300)
        self.assertEqual(prices["UGC Video (no posting)"], 460)
        for row in rows:
            self.assertTrue(row["basis"])
            self.assertGreater(row["price"], 0)
            self.assertLessEqual(len(row["deliverable"]), 46)

    def test_estimate_empty_kit(self):
        r = self.c.post("/api/estimate", json={"kit": blank_json()})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["rows"], [])

    def test_estimate_without_avg_views_uses_followers(self):
        kit = {"profile": {}, "platforms": [{"name": "TikTok", "followers": 10000, "avgViews": 0, "engagement": 0}]}
        rows = self.c.post("/api/estimate", json={"kit": kit}).get_json()["rows"]
        self.assertTrue(rows)
        self.assertIn("of followers", rows[0]["basis"])  # 45% of 10k = 4.5K views x $20 CPM = $90 -> floor 100
        self.assertEqual(rows[0]["price"], 100)

    def test_estimator_units(self):
        self.assertEqual(round10(744.9), 740)
        self.assertEqual(round10(745.0), 750)
        self.assertEqual(engagement_factor(0), 1.0)
        self.assertEqual(engagement_factor(3), 1.0)
        self.assertEqual(engagement_factor(10), 1.35)
        self.assertEqual(engagement_factor(0.5), 0.75)
        self.assertEqual(platform_key("X / Twitter"), "x")
        self.assertEqual(platform_key("My Newsletter"), "newsletter")
        self.assertEqual(platform_key("Threads"), "other")
        # many platforms never exceed MAX_ROWS
        kit = normalize_kit({"platforms": [
            {"name": "Instagram", "followers": 50000, "avgViews": 10000, "engagement": 4},
            {"name": "TikTok", "followers": 40000, "avgViews": 12000, "engagement": 5},
            {"name": "YouTube", "followers": 30000, "avgViews": 8000, "engagement": 3},
            {"name": "LinkedIn", "followers": 20000, "avgViews": 5000, "engagement": 2},
        ]})
        rows = estimate_rates(kit)
        self.assertLessEqual(len(rows), 8)
        names = [r["deliverable"] for r in rows]
        self.assertEqual(len(names), len(set(names)))


class LicensingAPI(Base):
    def test_key_generation_and_verification(self):
        for plan in ["monthly", "lifetime"]:
            key = licensing.generate_key(plan, "s3cret")
            self.assertRegex(key, r"^RK-[A-Z2-7]{4}-[A-Z2-7]{4}-[A-Z2-7]{4}-[A-Z2-7]{4}$")
            info = licensing.verify_key(key, "s3cret")
            self.assertEqual(info["plan"], plan)
            # tampering breaks the signature
            flipped = key[:-1] + ("A" if key[-1] != "A" else "B")
            self.assertIsNone(licensing.verify_key(flipped, "s3cret"))
            self.assertIsNone(licensing.verify_key(key, "other-secret"))
        self.assertIsNone(licensing.verify_key(""))
        self.assertIsNone(licensing.verify_key("nonsense"))
        self.assertIsNone(licensing.verify_key("RK-0000-0000-0000-0000"))
        # lower-case and missing prefix are tolerated
        key = licensing.generate_key("monthly", "s3cret")
        self.assertIsNotNone(licensing.verify_key(key.lower(), "s3cret"))
        self.assertIsNotNone(licensing.verify_key(key.replace("RK-", ""), "s3cret"))

    def test_tokens(self):
        tok = licensing.issue_token("monthly", "abcd1234", "s3cret", now=1_000_000)
        self.assertEqual(licensing.verify_token(tok, "s3cret", now=1_000_100)["plan"], "monthly")
        self.assertIsNone(licensing.verify_token(tok, "s3cret", now=1_000_000 + 31 * 24 * 3600))  # expired
        self.assertIsNone(licensing.verify_token(tok, "wrong", now=1_000_100))
        self.assertIsNone(licensing.verify_token(tok + "x", "s3cret", now=1_000_100))
        life = licensing.issue_token("lifetime", "k", "s3cret", now=1_000_000)
        self.assertEqual(licensing.verify_token(life, "s3cret", now=1_000_000 + 5 * 365 * 24 * 3600)["plan"], "lifetime")

    def test_activate_endpoint(self):
        key = licensing.generate_key("monthly")
        j = self.activate(key)
        self.assertTrue(j["pro"])
        self.assertEqual(j["plan"], "monthly")
        st = self.c.post("/api/license/status", json={"token": j["token"]}).get_json()
        self.assertEqual(st, {"pro": True, "plan": "monthly"})
        r = self.c.post("/api/license/activate", json={"key": "RK-AAAA-BBBB-CCCC-DDDD"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"], "invalid_key")
        r = self.c.post("/api/license/activate", json={})
        self.assertEqual(r.status_code, 400)
        st = self.c.post("/api/license/status", json={"token": "garbage"}).get_json()
        self.assertEqual(st, {"pro": False, "plan": None})
        st = self.c.post("/api/license/status", json={}).get_json()
        self.assertFalse(st["pro"])

    def test_gumroad_key_activation(self):
        from unittest import mock
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["url"] = req.full_url
            captured["data"] = req.data.decode()
            captured["method"] = req.get_method()
            return _FakeResp({"success": True, "purchase": {
                "id": "sale-123", "refunded": False, "chargebacked": False, "disputed": False}})

        key = "6F0E4C97-B72A4E69-A11BF6C4-AF6517E7"
        with mock.patch.object(licensing.urllib.request, "urlopen", side_effect=fake_urlopen):
            r = self.c.post("/api/license/activate", json={"key": key})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        j = r.get_json()
        self.assertTrue(j["pro"])
        self.assertEqual(j["plan"], "lifetime")
        self.assertEqual(j["method"], "gumroad")
        self.assertEqual(captured["url"], licensing.GUMROAD_VERIFY_URL)
        self.assertEqual(captured["method"], "POST")
        self.assertIn("product_id=" + licensing.DEFAULT_GUMROAD_PRODUCT_ID.replace("=", "%3D"), captured["data"])
        self.assertIn("license_key=" + key, captured["data"])
        self.assertIn("increment_uses_count=false", captured["data"])
        st = self.c.post("/api/license/status", json={"token": j["token"]}).get_json()
        self.assertEqual(st, {"pro": True, "plan": "lifetime"})

    def test_gumroad_rejects_refunded_or_failed(self):
        from unittest import mock
        key = "11111111-2222-3333-4444-555555555555"
        rejects = [
            {"success": True, "purchase": {"id": "x", "refunded": True}},
            {"success": True, "purchase": {"id": "x", "chargebacked": True}},
            {"success": True, "purchase": {"id": "x", "disputed": True}},
            {"success": False},
            {"oops": 1},
        ]
        for payload in rejects:
            with mock.patch.object(licensing.urllib.request, "urlopen", return_value=_FakeResp(payload)):
                r = self.c.post("/api/license/activate", json={"key": key})
            self.assertEqual(r.status_code, 400, payload)
        with mock.patch.object(licensing.urllib.request, "urlopen", side_effect=OSError("offline")):
            r = self.c.post("/api/license/activate", json={"key": key})
        self.assertEqual(r.status_code, 400)

    def test_malformed_local_key_never_hits_remote(self):
        from unittest import mock
        with mock.patch.object(licensing.urllib.request, "urlopen", side_effect=AssertionError("remote called")):
            r = self.c.post("/api/license/activate", json={"key": "RK-NOPE-NOPE-NOPE-NOPE"})
        self.assertEqual(r.status_code, 400)

    def test_gumroad_backend_switch(self):
        from unittest import mock
        old = os.environ.get("LICENSE_BACKEND")
        try:
            os.environ["LICENSE_BACKEND"] = "local"
            self.assertFalse(licensing.gumroad_enabled())
            with mock.patch.object(licensing.urllib.request, "urlopen", side_effect=AssertionError("remote called")):
                r = self.c.post("/api/license/activate", json={"key": "11111111-2222-3333-4444-555555555555"})
            self.assertEqual(r.status_code, 400)
            os.environ["LICENSE_BACKEND"] = "auto"
            self.assertTrue(licensing.gumroad_enabled())
        finally:
            if old is None:
                os.environ.pop("LICENSE_BACKEND", None)
            else:
                os.environ["LICENSE_BACKEND"] = old


class KitModel(unittest.TestCase):
    def test_limits_and_parsing(self):
        k = normalize_kit({
            "profile": {"name": "  Maya   Chen  ", "followers": 1},
            "platforms": [
                {"name": "Instagram", "followers": "84K", "avgViews": "22,000", "engagement": "5.8%"},
                {"name": "TikTok", "followers": 100, "avgViews": 0, "engagement": 0},
            ],
            "rates": [{"deliverable": "Reel", "price": "$1,800"}],
            "audience": {"ages": [{"label": "", "pct": 50}, {"label": "old", "pct": 0}]},
            "brands": "Aesop, Muji",
        })
        self.assertEqual(k["profile"]["name"], "Maya Chen")
        self.assertEqual(k["platforms"][0]["followers"], 84_000)
        self.assertEqual(k["platforms"][0]["avgViews"], 22_000)
        self.assertEqual(k["platforms"][0]["engagement"], 5.8)
        self.assertEqual(k["rates"][0]["price"], 1800)
        self.assertEqual(k["audience"]["ages"], [{"label": "18-24", "pct": 50.0}])
        self.assertEqual(len(k["brands"]), 2)

    def test_long_strings_truncated_with_ellipsis(self):
        k = normalize_kit({"profile": {"name": "N" * 200, "bio": "b" * 5000}})
        self.assertLessEqual(len(k["profile"]["name"]), 56)
        self.assertTrue(k["profile"]["name"].endswith("\u2026"))
        self.assertLessEqual(len(k["profile"]["bio"]), 520)

    def test_photo_validation(self):
        good = sample_kit_with_photo()["profile"]["photo"]
        self.assertTrue(normalize_kit({"profile": {"photo": good}})["profile"]["photo"].startswith("data:image/"))
        self.assertEqual(normalize_kit({"profile": {"photo": "data:text/html;base64,PHNjcmlwdD4="}})["profile"]["photo"], "")
        self.assertEqual(normalize_kit({"profile": {"photo": "javascript:alert(1)"}})["profile"]["photo"], "")
        self.assertEqual(normalize_kit({"profile": {"photo": good + "A" * 500000}})["profile"]["photo"], "")

    def test_totals_and_formatting(self):
        t = totals(SAMPLE)
        self.assertEqual(t["totalReach"], 127_900)
        self.assertEqual(t["engagement"], 6.3)
        self.assertEqual(t["avgViews"], 24_033)
        self.assertEqual(compact(127900), "127.9K")
        self.assertEqual(compact(1_380_000), "1.38M")
        self.assertEqual(money(2400), "$2,400")
        self.assertEqual(initials("Maya Chen"), "MC")
        self.assertEqual(initials("Cher"), "C")
        self.assertEqual(initials(""), "K")

    def test_themes_meta(self):
        tl = theme_public_list()
        self.assertEqual(len(tl), 4)
        for t in tl:
            self.assertEqual(set(t.keys()), {"id", "name", "blurb", "pro", "swatch", "motif"})
        self.assertEqual([t["id"] for t in tl if not t["pro"]], ["editorial"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Kitwright — Flask backend for the media kit & rate card generator.

Run locally:
    python3 app.py                      -> http://127.0.0.1:5080/  (and /app)
    RATEKIT_DEV_MODE=1 python3 app.py   -> adds a demo licence key to the pricing modal

Routes
------
GET  /                       landing page
GET  /app                    kit builder
GET  /samples/<file>         pre-rendered sample PDFs
GET  /api/health             liveness + build info
GET  /api/config             prices, checkout links, themes, dev flag
GET  /api/sample             sample kit (fictional persona) for the builder
POST /api/render             {kit, format: preview|pdf|png, pages?, page?, token?}
POST /api/estimate           {kit} -> suggested rate rows
POST /api/license/activate   {key} -> {pro, plan, token}
POST /api/license/status     {token} -> {pro, plan}

Privacy: kits are processed in memory for the duration of one request and are
never written to disk or a database. There are no accounts and no cookies.

Checkout: set CHECKOUT_URL_LIFETIME (e.g. the Gumroad product link) and
CHECKOUT_PROVIDER; buyers paste the licence key from their receipt into the
pricing modal, and /api/license/activate verifies it (local HMAC keys, then
Gumroad, then LemonSqueezy) without any API token.
"""

from __future__ import annotations

import io
import mimetypes
import os
import re
import sys

mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("image/svg+xml", ".svg")

from flask import Flask, jsonify, request, send_file, send_from_directory

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import licensing  # noqa: E402
from estimator import estimate_rates  # noqa: E402
from kit import normalize_kit, sample_kit_with_photo  # noqa: E402
from renderer import FONT_FILES, build_pdf, register_fonts, render_png, render_preview  # noqa: E402
from themes import theme_public_list  # noqa: E402

VERSION = "1.0.0"
PRICES = {"monthly": 9, "lifetime": 19, "currency": "USD"}
PREVIEW_DPI = int(os.environ.get("PREVIEW_DPI", "86"))
PNG_DPI = 150
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")
SAMPLES_DIR = os.path.join(APP_DIR, "samples")

app = Flask(__name__, static_folder=os.path.join(APP_DIR, "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 700 * 1024  # photo data URL + kit JSON
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 3600
app.json.ensure_ascii = False
app.json.sort_keys = False

register_fonts()


# ----------------------------------------------------------------- helpers
def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return (s[:40] or "creator")


def _checkout_config() -> dict:
    monthly = (os.environ.get("CHECKOUT_URL_MONTHLY") or "").strip()
    lifetime = (os.environ.get("CHECKOUT_URL_LIFETIME") or "").strip()
    provider = (os.environ.get("CHECKOUT_PROVIDER") or "").strip()
    if not provider and (monthly or lifetime):
        joined = (monthly + " " + lifetime).lower()
        if "gumroad" in joined:
            provider = "Gumroad"
        elif "lemonsqueezy" in joined:
            provider = "LemonSqueezy"
        elif "stripe" in joined:
            provider = "Stripe"
        else:
            provider = "Checkout"
    return {"monthly": monthly, "lifetime": lifetime, "provider": provider}


def _dev_mode() -> bool:
    return (os.environ.get("RATEKIT_DEV_MODE") or "").strip() == "1"


def _pro_from_token(token) -> tuple[bool, dict | None]:
    info = licensing.verify_token(token if isinstance(token, str) else "")
    return (bool(info), info)


def _serve_page(filename: str):
    resp = send_file(os.path.join(TEMPLATES_DIR, filename), mimetype="text/html")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


# ----------------------------------------------------------------- pages
@app.get("/")
def page_index():
    return _serve_page("index.html")


@app.get("/app")
def page_builder():
    return _serve_page("builder.html")


@app.get("/favicon.ico")
def favicon():
    return send_from_directory(os.path.join(APP_DIR, "static", "img"), "favicon.svg", mimetype="image/svg+xml")


@app.get("/robots.txt")
def robots():
    body = "User-agent: *\nAllow: /\n"
    resp = app.response_class(body, mimetype="text/plain")
    return resp


@app.get("/samples/<path:filename>")
def sample_file(filename):
    if not re.fullmatch(r"sample-media-kit-[a-z]+(-preview)?\.pdf", filename):
        return _not_found()
    return send_from_directory(SAMPLES_DIR, filename, mimetype="application/pdf")


# ----------------------------------------------------------------- API
@app.get("/api/health")
def api_health():
    return jsonify({
        "ok": True,
        "app": "kitwright",
        "version": VERSION,
        "fonts": len(FONT_FILES),
        "themes": len(theme_public_list()),
        "year": __import__("datetime").date.today().year,
    })


@app.get("/api/config")
def api_config():
    co = _checkout_config()
    dev = _dev_mode()
    resp = jsonify({
        "product": "Kitwright",
        "version": VERSION,
        "prices": PRICES,
        "checkout": {"monthly": co["monthly"], "lifetime": co["lifetime"]},
        "provider": co["provider"],
        "dev_mode": dev,
        "demo_license_key": licensing.generate_key("lifetime") if dev else None,
        "themes": theme_public_list(),
        "default_secret": licensing.using_default_secret(),
    })
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/api/sample")
def api_sample():
    kit = normalize_kit(sample_kit_with_photo())
    resp = jsonify({"kit": kit})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/api/estimate")
def api_estimate():
    data = request.get_json(silent=True) or {}
    kit = normalize_kit(data.get("kit"))
    rows = estimate_rates(kit)
    return jsonify({
        "rows": rows,
        "count": len(rows),
        "note": "Starting-point estimates from public CPM ranges — adjust them to your own past deals.",
    })


@app.post("/api/render")
def api_render():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "bad_request"}), 400
    kit = normalize_kit(data.get("kit"))
    pro, _info = _pro_from_token(data.get("token"))
    fmt = str(data.get("format") or "preview").lower()
    name = kit["profile"].get("name") or "Creator"

    if fmt == "preview":
        pages = data.get("pages")
        idxs = None
        if isinstance(pages, list):
            idxs = []
            for p in pages[:3]:
                try:
                    idxs.append(int(p))
                except (TypeError, ValueError):
                    continue
        out = render_preview(kit, pro=pro, dpi=PREVIEW_DPI, pages=idxs)
        resp = jsonify(out)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    if fmt == "pdf":
        pdf = build_pdf(kit, pro=pro)
        resp = send_file(
            io.BytesIO(pdf),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"{_slug(name)}-media-kit.pdf",
            max_age=0,
        )
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Kitwright-Pro"] = "1" if pro else "0"
        return resp

    if fmt == "png":
        if not pro:
            return jsonify({"error": "pro_required", "message": "PNG export is part of Pro."}), 402
        try:
            page = int(data.get("page") or 0)
        except (TypeError, ValueError):
            page = 0
        page = max(0, min(2, page))
        png = render_png(kit, page=page, pro=True, dpi=PNG_DPI)
        resp = send_file(
            io.BytesIO(png),
            mimetype="image/png",
            as_attachment=True,
            download_name=f"{_slug(name)}-media-kit-page-{page + 1}.png",
            max_age=0,
        )
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return jsonify({"error": "bad_format", "message": "format must be preview, pdf or png"}), 400


@app.post("/api/license/activate")
def api_activate():
    data = request.get_json(silent=True) or {}
    key = str(data.get("key") or "")[:160]
    res = licensing.activate(key)
    if not res:
        return jsonify({
            "error": "invalid_key",
            "message": "That licence key is not valid. Check it for typos or contact support.",
        }), 400
    token = licensing.issue_token(res["plan"], res.get("kid", ""))
    return jsonify({"pro": True, "plan": res["plan"], "token": token, "method": res.get("method", "local")})


@app.post("/api/license/status")
def api_status():
    data = request.get_json(silent=True) or {}
    pro, info = _pro_from_token(data.get("token"))
    return jsonify({"pro": pro, "plan": info["plan"] if info else None})


# ----------------------------------------------------------------- errors
def _not_found():
    if request.path.startswith("/api/"):
        return jsonify({"error": "not_found"}), 404
    return app.response_class("Not found. <a href='/'>Back to Kitwright</a>", status=404, mimetype="text/html")


@app.errorhandler(404)
def handle_404(_e):
    return _not_found()


@app.errorhandler(405)
def handle_405(_e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "method_not_allowed"}), 405
    return "Method not allowed", 405


@app.errorhandler(413)
def handle_413(_e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "too_large", "message": "That photo is too large — try an image under 350 KB."}), 413
    return "Request too large", 413


@app.errorhandler(500)
def handle_500(_e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "server_error", "message": "Something went wrong rendering your kit. Please try again."}), 500
    return "Server error", 500


@app.after_request
def _security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if resp.mimetype == "text/html":
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'self'; "
            "base-uri 'self'; form-action 'self'",
        )
    return resp


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5080"))
    debug = (os.environ.get("FLASK_DEBUG") or "") == "1"
    if licensing.using_default_secret():
        print("[kitwright] LICENSE_SECRET is not set: using the built-in development secret. "
              "Set LICENSE_SECRET before issuing real licences.", flush=True)
    app.run(host=host, port=port, debug=debug, threaded=True)

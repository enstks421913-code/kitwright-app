"""Offline-verifiable licence keys and short-lived Pro session tokens.

Keys look like ``RK-XXXX-XXXX-XXXX-XXXX`` (16 base32 characters = 10 bytes:
1 plan byte + 5 random bytes + 4-byte HMAC tag). They are generated and
verified with a shared secret (``LICENSE_SECRET``), so Kitwright needs no
database and stores nothing about the buyer.

For paid orders made through Gumroad, ``activate_gumroad`` calls the public
licence verification endpoint (no API token required) with the buyer's
licence key and the product id (``GUMROAD_PRODUCT_ID``), and maps a valid,
non-refunded purchase to a lifetime session token. Set
``LICENSE_BACKEND=gumroad`` or ``auto`` to enable that fallback.

LemonSqueezy keys are still accepted when ``LICENSE_BACKEND=lemonsqueezy`` or
``auto``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

KEY_PREFIX = "RK"
PLAN_CODES = {1: "monthly", 2: "lifetime"}
CODE_PLANS = {v: k for k, v in PLAN_CODES.items()}
DEV_SECRET = "kitwright-local-dev-secret-change-me"

TOKEN_TTL = {"monthly": 30 * 24 * 3600, "lifetime": 10 * 365 * 24 * 3600}

LEMONSQUEEZY_ACTIVATE_URL = "https://api.lemonsqueezy.com/v1/licenses/activate"
GUMROAD_VERIFY_URL = "https://api.gumroad.com/v2/licenses/verify"
# Public product id of "Kitwright Pro — Lifetime Media Kit Unlock" (shown to
# buyers on the product's content page — not a secret). Override with the
# GUMROAD_PRODUCT_ID environment variable to point at another product.
DEFAULT_GUMROAD_PRODUCT_ID = "hcDxcbXDPc4ZriTeHTahaw=="


def get_secret() -> str:
    return os.environ.get("LICENSE_SECRET") or DEV_SECRET


def using_default_secret() -> bool:
    return not os.environ.get("LICENSE_SECRET")


# ------------------------------------------------------------------ key codec
def _sign(secret: str, msg: bytes) -> bytes:
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).digest()


def _b32(data: bytes) -> str:
    return base64.b32encode(data).decode("ascii").rstrip("=")


def _unb32(text: str) -> bytes | None:
    pad = "=" * ((8 - len(text) % 8) % 8)
    try:
        return base64.b32decode(text + pad, casefold=True)
    except Exception:
        return None


def generate_key(plan: str, secret: str | None = None) -> str:
    """Operator tool: mint a licence key for 'monthly' or 'lifetime'."""
    if plan not in CODE_PLANS:
        raise ValueError("plan must be 'monthly' or 'lifetime'")
    secret = secret or get_secret()
    payload = bytes([CODE_PLANS[plan]]) + secrets.token_bytes(5)
    tag = _sign(secret, b"kitwright-license-v1:" + payload)[:4]
    raw = payload + tag
    b32 = _b32(raw)  # 10 bytes -> 16 chars
    groups = [b32[i:i + 4] for i in range(0, 16, 4)]
    return f"{KEY_PREFIX}-" + "-".join(groups)


_KEY_RE = re.compile(r"^\s*(?:RK[-\s]?)?([A-Za-z0-9]{16})\s*$")


def normalize_key(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", (key or "")).upper().removeprefix(KEY_PREFIX)


def verify_key(key: str, secret: str | None = None) -> dict | None:
    """Return {'plan': ..., 'kid': fingerprint} for a valid key, else None."""
    normalized = normalize_key(key)
    if len(normalized) != 16:
        return None
    raw = _unb32(normalized)
    if raw is None or len(raw) != 10:
        return None
    payload, tag = raw[:6], raw[6:]
    secret = secret or get_secret()
    expect = _sign(secret, b"kitwright-license-v1:" + payload)[:4]
    if not hmac.compare_digest(tag, expect):
        return None
    plan = PLAN_CODES.get(payload[0])
    if not plan:
        return None
    kid = hashlib.sha256(payload).hexdigest()[:8]
    return {"plan": plan, "kid": kid}


# ------------------------------------------------------------------ token codec
def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64d(text: str) -> bytes | None:
    pad = "=" * ((4 - len(text) % 4) % 4)
    try:
        return base64.urlsafe_b64decode(text + pad)
    except Exception:
        return None


def issue_token(plan: str, kid: str = "", secret: str | None = None, now: int | None = None) -> str:
    secret = secret or get_secret()
    iat = int(now if now is not None else time.time())
    body = {
        "p": plan,
        "k": kid,
        "i": iat,
        "e": iat + TOKEN_TTL.get(plan, TOKEN_TTL["monthly"]),
        "n": secrets.token_hex(4),
    }
    b = _b64e(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    sig = _b64e(_sign(secret, b"kitwright-token-v1:" + b.encode("ascii")))[:22]
    return f"{b}.{sig}"


def verify_token(token: str, secret: str | None = None, now: int | None = None) -> dict | None:
    """Return {'plan': ..., 'kid': ...} for a valid unexpired token, else None."""
    if not token or not isinstance(token, str) or token.count(".") != 1:
        return None
    b, sig = token.split(".")
    secret = secret or get_secret()
    expect = _b64e(_sign(secret, b"kitwright-token-v1:" + b.encode("ascii")))[:22]
    if not hmac.compare_digest(sig, expect):
        return None
    raw = _b64d(b)
    if raw is None:
        return None
    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    cur = int(now if now is not None else time.time())
    if not isinstance(body, dict) or body.get("p") not in TOKEN_TTL or int(body.get("e", 0)) < cur:
        return None
    return {"plan": body["p"], "kid": body.get("k", "")}


# ------------------------------------------------------------------ Gumroad
def gumroad_product_id() -> str:
    return (os.environ.get("GUMROAD_PRODUCT_ID") or DEFAULT_GUMROAD_PRODUCT_ID).strip()


def gumroad_enabled() -> bool:
    return backend() in ("gumroad", "auto") and bool(gumroad_product_id())


def activate_gumroad(license_key: str) -> dict | None:
    """Verify a Gumroad-issued licence key via Gumroad's public verify API.

    Returns {'plan': 'lifetime', 'sale_id': ...} for a valid, non-refunded
    purchase, else None. No API token is needed: Gumroad authenticates the
    check with the product id plus the licence key itself.
    """
    product_id = gumroad_product_id()
    if not product_id:
        return None
    data = urllib.parse.urlencode({
        "product_id": product_id,
        "license_key": license_key.strip(),
        "increment_uses_count": "false",
    }).encode()
    req = urllib.request.Request(
        GUMROAD_VERIFY_URL,
        data=data,
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    if not isinstance(payload, dict) or not payload.get("success"):
        return None
    purchase = payload.get("purchase") or {}
    if not isinstance(purchase, dict):
        return None
    # A refunded, charged-back or disputed sale no longer unlocks Pro.
    if purchase.get("refunded") or purchase.get("chargebacked") or purchase.get("disputed"):
        return None
    sale_id = str(purchase.get("id") or payload.get("sale_id") or "")[:16]
    # Kitwright Pro on Gumroad is the lifetime unlock (one-off purchase).
    return {"plan": "lifetime", "sale_id": sale_id}


def looks_like_local_key(key: str) -> bool:
    """RK-XXXX-XXXX-XXXX-XXXX style key (16 base32 chars after stripping)."""
    return len(normalize_key(key)) == 16


# ------------------------------------------------------------------ LemonSqueezy
def backend() -> str:
    return (os.environ.get("LICENSE_BACKEND") or "auto").strip().lower()


def lemonsqueezy_enabled() -> bool:
    return backend() in ("lemonsqueezy", "auto")


def activate_lemonsqueezy(license_key: str, instance_name: str = "Kitwright Web") -> dict | None:
    """Validate a LemonSqueezy-issued key via their public activation API.

    Returns {'plan': 'monthly'|'lifetime', 'license_key_id': ...} or None.
    Only called when the local key format does not match and the backend allows.
    """
    data = urllib.parse.urlencode({"license_key": license_key.strip(), "instance_name": instance_name}).encode()
    req = urllib.request.Request(
        LEMONSQUEEZY_ACTIVATE_URL,
        data=data,
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    if not payload.get("activated"):
        return None
    lic = payload.get("license_key") or {}
    if lic.get("status") != "active":
        return None
    variant = str((payload.get("meta") or {}).get("variant_id") or "")
    life_id = (os.environ.get("LEMONSQUEEZY_LIFETIME_VARIANT_ID") or "").strip()
    plan = "lifetime" if (life_id and variant == life_id) else "monthly"
    return {"plan": plan, "license_key_id": str(lic.get("id") or "")[:12]}


def activate(key: str) -> dict | None:
    """Try the local key format first, then Gumroad, then LemonSqueezy."""
    key = (key or "").strip()
    if not key or len(key) > 120:
        return None
    local = verify_key(key)
    if local:
        return {"plan": local["plan"], "kid": local["kid"], "method": "local"}
    # A malformed key in the local RK-… format is answered locally (no remote
    # call) so typos never leak to a third-party API.
    if looks_like_local_key(key):
        return None
    if gumroad_enabled():
        remote = activate_gumroad(key)
        if remote:
            kid = hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]
            return {"plan": remote["plan"], "kid": kid, "method": "gumroad"}
    if lemonsqueezy_enabled():
        remote = activate_lemonsqueezy(key)
        if remote:
            kid = hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]
            return {"plan": remote["plan"], "kid": kid, "method": "lemonsqueezy"}
    return None

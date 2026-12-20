"""Kit data model: validation, normalisation and small formatting helpers.

A "kit" is the plain dict the builder sends to POST /api/render. It is
normalised here into a bounded, predictable shape before the renderer touches
it. Nothing in this module persists anything: kits live in memory for the
duration of one HTTP request (and in the visitor's own localStorage).
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- limits
LIMITS = {
    "name": 56,
    "handle": 40,
    "title": 70,
    "tagline": 150,
    "bio": 520,
    "location": 56,
    "email": 110,
    "website": 80,
    "cta": 120,
    "pin_name": 30,
    "pin_handle": 30,
    "deliverable": 46,
    "rate_desc": 110,
    "pkg_name": 28,
    "pkg_item": 64,
    "pkg_note": 90,
    "brand": 26,
    "quote": 260,
    "quote_author": 50,
    "quote_role": 60,
    "age_label": 14,
    "loc_label": 26,
}
MAX_PLATFORMS = 4
MAX_RATES = 8
MAX_PACKAGES = 3
MAX_PKG_ITEMS = 5
MAX_BRANDS = 12
MAX_AGES = 6
MAX_LOCATIONS = 5
PHOTO_MAX_CHARS = 420_000
MONEY_CAP = 5_000_000
COUNT_CAP = 2_000_000_000

PHOTO_RE = re.compile(r"^data:image/(png|jpe?g|webp);base64,[A-Za-z0-9+/=\s]+$")

DEFAULT_AGE_LABELS = ["18-24", "25-34", "35-44", "45-54", "55+"]


def _clean(v, max_len):
    """Single-line text: strip control chars, collapse whitespace, truncate."""
    if v is None:
        return ""
    if not isinstance(v, str):
        v = str(v)
    v = "".join(ch if (ch >= " " or ch == "\t") else " " for ch in v)
    v = re.sub(r"\s+", " ", v).strip()
    if len(v) > max_len:
        v = v[: max_len - 1].rstrip() + "\u2026"
    return v


def _to_number(v):
    """Parse 84,000 / 84K / 1.2M / $1,800 / 5.8% into a float, else None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if not isinstance(v, str):
        return None
    s = v.strip().replace(",", "").replace("$", "").replace("%", "").replace(" ", "")
    if not s:
        return None
    mult = 1.0
    if s[-1] in "kK":
        mult, s = 1_000.0, s[:-1]
    elif s[-1] in "mM":
        mult, s = 1_000_000.0, s[:-1]
    elif s[-1] in "bB":
        mult, s = 1_000_000_000.0, s[:-1]
    try:
        n = float(s) * mult
    except ValueError:
        return None
    if n != n or n in (float("inf"), float("-inf")):
        return None
    return n


def _count(v, cap=COUNT_CAP):
    n = _to_number(v)
    if n is None or n < 0:
        return 0
    return int(min(cap, round(n)))


def _pct(v):
    n = _to_number(v)
    if n is None or n < 0:
        return 0.0
    return round(min(100.0, n), 1)


def _money(v):
    n = _to_number(v)
    if n is None or n < 0:
        return 0
    return int(min(MONEY_CAP, round(n)))


def _str_list(v, max_items, max_len):
    if isinstance(v, str):
        parts = re.split(r"[\n,]", v)
    elif isinstance(v, list):
        parts = v
    else:
        return []
    out = []
    for p in parts:
        s = _clean(p, max_len)
        if s:
            out.append(s)
        if len(out) >= max_items:
            break
    return out


def _photo(v):
    if not isinstance(v, str):
        return ""
    s = v.strip()
    if not s or len(s) > PHOTO_MAX_CHARS:
        return ""
    if not PHOTO_RE.match(s):
        return ""
    return s


def normalize_kit(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}

    p = raw.get("profile") if isinstance(raw.get("profile"), dict) else {}
    profile = {
        "name": _clean(p.get("name"), LIMITS["name"]),
        "handle": _clean(p.get("handle"), LIMITS["handle"]),
        "title": _clean(p.get("title"), LIMITS["title"]),
        "tagline": _clean(p.get("tagline"), LIMITS["tagline"]),
        "bio": _clean(p.get("bio"), LIMITS["bio"]),
        "location": _clean(p.get("location"), LIMITS["location"]),
        "email": _clean(p.get("email"), LIMITS["email"]),
        "website": _clean(p.get("website"), LIMITS["website"]),
        "cta": _clean(p.get("cta"), LIMITS["cta"]),
        "photo": _photo(p.get("photo")),
    }

    platforms = []
    raw_platforms = raw.get("platforms") if isinstance(raw.get("platforms"), list) else []
    for item in raw_platforms:
        if not isinstance(item, dict):
            continue
        row = {
            "name": _clean(item.get("name") or "Instagram", LIMITS["pin_name"]),
            "handle": _clean(item.get("handle"), LIMITS["pin_handle"]),
            "followers": _count(item.get("followers")),
            "avgViews": _count(item.get("avgViews")),
            "engagement": _pct(item.get("engagement")),
        }
        if not row["name"]:
            row["name"] = "Platform"
        if row["followers"] == 0 and row["avgViews"] == 0 and not row["handle"]:
            continue
        platforms.append(row)
        if len(platforms) >= MAX_PLATFORMS:
            break

    a = raw.get("audience") if isinstance(raw.get("audience"), dict) else {}
    g = a.get("gender") if isinstance(a.get("gender"), dict) else {}
    gender = {"women": _pct(g.get("women")), "men": _pct(g.get("men")), "other": _pct(g.get("other"))}

    ages = []
    raw_ages = a.get("ages") if isinstance(a.get("ages"), list) else []
    for i, item in enumerate(raw_ages):
        if not isinstance(item, dict):
            continue
        label = _clean(item.get("label"), LIMITS["age_label"]) or (
            DEFAULT_AGE_LABELS[i] if i < len(DEFAULT_AGE_LABELS) else ""
        )
        pct = _pct(item.get("pct"))
        if label and pct > 0:
            ages.append({"label": label, "pct": pct})
        if len(ages) >= MAX_AGES:
            break

    locations = []
    raw_locs = a.get("locations") if isinstance(a.get("locations"), list) else []
    for item in raw_locs:
        if not isinstance(item, dict):
            continue
        label = _clean(item.get("label"), LIMITS["loc_label"])
        pct = _pct(item.get("pct"))
        if label and pct > 0:
            locations.append({"label": label, "pct": pct})
        if len(locations) >= MAX_LOCATIONS:
            break

    rates = []
    raw_rates = raw.get("rates") if isinstance(raw.get("rates"), list) else []
    for item in raw_rates:
        if not isinstance(item, dict):
            continue
        row = {
            "deliverable": _clean(item.get("deliverable"), LIMITS["deliverable"]),
            "description": _clean(item.get("description"), LIMITS["rate_desc"]),
            "price": _money(item.get("price")),
        }
        if row["deliverable"]:
            rates.append(row)
        if len(rates) >= MAX_RATES:
            break

    packages = []
    raw_pkgs = raw.get("packages") if isinstance(raw.get("packages"), list) else []
    for item in raw_pkgs:
        if not isinstance(item, dict):
            continue
        pkg = {
            "name": _clean(item.get("name"), LIMITS["pkg_name"]),
            "price": _money(item.get("price")),
            "includes": _str_list(item.get("includes"), MAX_PKG_ITEMS, LIMITS["pkg_item"]),
            "note": _clean(item.get("note"), LIMITS["pkg_note"]),
        }
        if pkg["name"] and (pkg["price"] > 0 or pkg["includes"] or pkg["note"]):
            packages.append(pkg)
        if len(packages) >= MAX_PACKAGES:
            break

    t = raw.get("testimonial") if isinstance(raw.get("testimonial"), dict) else {}
    testimonial = {
        "quote": _clean(t.get("quote"), LIMITS["quote"]),
        "author": _clean(t.get("author"), LIMITS["quote_author"]),
        "role": _clean(t.get("role"), LIMITS["quote_role"]),
    }
    if not testimonial["quote"]:
        testimonial = {"quote": "", "author": "", "role": ""}

    brands = _str_list(raw.get("brands"), MAX_BRANDS, LIMITS["brand"])

    theme = raw.get("theme") if isinstance(raw.get("theme"), str) else "editorial"
    theme = theme.strip().lower() if theme else "editorial"

    accent = raw.get("accent") if isinstance(raw.get("accent"), str) else ""
    accent = accent.strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent or ""):
        accent = ""

    return {
        "profile": profile,
        "platforms": platforms,
        "audience": {"gender": gender, "ages": ages, "locations": locations},
        "rates": rates,
        "packages": packages,
        "brands": brands,
        "testimonial": testimonial,
        "theme": theme,
        "accent": accent,
    }


# ---------------------------------------------------------------- metrics
def totals(kit: dict) -> dict:
    """Derived headline numbers: total reach, weighted engagement, avg views."""
    platforms = kit.get("platforms") or []
    total_reach = sum(int(p.get("followers") or 0) for p in platforms)
    weight = sum(int(p.get("followers") or 0) for p in platforms if p.get("engagement"))
    if weight > 0:
        eng = sum(float(p.get("engagement") or 0) * int(p.get("followers") or 0) for p in platforms if p.get("engagement")) / weight
    else:
        engs = [float(p.get("engagement") or 0) for p in platforms if p.get("engagement")]
        eng = sum(engs) / len(engs) if engs else 0.0
    views = [int(p.get("avgViews") or 0) for p in platforms if p.get("avgViews")]
    avg_views = int(round(sum(views) / len(views))) if views else 0
    return {"totalReach": total_reach, "engagement": round(eng, 1), "avgViews": avg_views}


def compact(n) -> str:
    """138400 -> '138.4K', 1384000 -> '1.38M', 950 -> '950'."""
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "0"
    if n >= 1_000_000:
        s = f"{n / 1_000_000:.2f}".rstrip("0").rstrip(".")
        return s + "M"
    if n >= 1_000:
        s = f"{n / 1_000:.1f}".rstrip("0").rstrip(".")
        return s + "K"
    return str(int(round(n)))


def money(n) -> str:
    try:
        return "$" + f"{int(round(float(n))):,}"
    except (TypeError, ValueError):
        return "$0"


def initials(name: str) -> str:
    parts = [w for w in re.split(r"\s+", (name or "").strip()) if w]
    if not parts:
        return "K"
    if len(parts) == 1:
        return parts[0][:1].upper()
    return (parts[0][:1] + parts[-1][:1]).upper()


# ---------------------------------------------------------------- sample kit
SAMPLE_KIT = {
    "profile": {
        "name": "Maya Chen",
        "handle": "@mayacreates",
        "title": "Lifestyle & Slow Living Creator",
        "tagline": "Helping busy twenty-somethings slow down, cook at home, and love the space they live in.",
        "bio": (
            "Maya Chen is a lifestyle creator based in Austin, Texas. For four years she has documented slow "
            "mornings, seasonal recipes and attainable home styling for an audience that treats her feed like "
            "a favourite magazine. Her work has been commissioned by wellness, home and pantry brands looking "
            "for warm, cinematic storytelling."
        ),
        "location": "Austin, TX",
        "email": "hello@mayacreates.co",
        "website": "mayacreates.co",
        "cta": "Currently booking Q1 2027 partnerships. Replies within 48 hours.",
        "photo": "",
    },
    "platforms": [
        {"name": "Instagram", "handle": "@mayacreates", "followers": 84000, "avgViews": 22000, "engagement": 5.8},
        {"name": "TikTok", "handle": "@mayacreates", "followers": 31500, "avgViews": 41000, "engagement": 8.4},
        {"name": "YouTube", "handle": "@mayacreates", "followers": 12400, "avgViews": 9100, "engagement": 4.6},
    ],
    "audience": {
        "gender": {"women": 78, "men": 20, "other": 2},
        "ages": [
            {"label": "18-24", "pct": 24},
            {"label": "25-34", "pct": 46},
            {"label": "35-44", "pct": 20},
            {"label": "45-54", "pct": 7},
            {"label": "55+", "pct": 3},
        ],
        "locations": [
            {"label": "United States", "pct": 68},
            {"label": "Canada", "pct": 9},
            {"label": "United Kingdom", "pct": 8},
            {"label": "Australia", "pct": 6},
            {"label": "Germany", "pct": 4},
        ],
    },
    "rates": [
        {"deliverable": "Instagram Reel", "description": "Dedicated 30–45s vertical video, 30-day usage", "price": 740},
        {"deliverable": "Instagram Carousel", "description": "4–6 slide photo story in feed", "price": 450},
        {"deliverable": "Instagram Story Set", "description": "3 frames with link sticker, 24h", "price": 160},
        {"deliverable": "TikTok Video", "description": "Dedicated 21–34s video, organic posting", "price": 1110},
        {"deliverable": "YouTube Dedicated Video", "description": "Full-length dedicated video", "price": 300},
        {"deliverable": "UGC Video (no posting)", "description": "Brand-owned content: script, shoot, edit, 2 revision rounds", "price": 460},
    ],
    "packages": [
        {
            "name": "The Starter",
            "price": 950,
            "includes": ["1 Instagram Reel", "3 Stories with link sticker", "20-day usage rights"],
            "note": "Best for product launches and seasonal drops.",
        },
        {
            "name": "The Storyteller",
            "price": 2400,
            "includes": ["2 Reels + 1 Carousel", "2 TikTok videos", "6 Stories", "30-day paid usage rights"],
            "note": "Most booked: a full week of sponsored content.",
        },
        {
            "name": "The Partner",
            "price": 5800,
            "includes": ["30-day ambassador retainer", "3 Reels, 3 TikToks, 1 YouTube integration", "4 dedicated Story days", "Event or shoot-day coverage"],
            "note": "For ongoing ambassador programmes.",
        },
    ],
    "brands": ["Aesop", "Muji", "Oatly", "Calm", "West Elm", "HelloFresh", "Everlane"],
    "testimonial": {
        "quote": "Maya made a 30-second Reel feel like a short film. It outperformed our paid ads by 3x and sold out our launch shade in four days.",
        "author": "Jenna Park",
        "role": "Brand Lead, Juniper Skin",
    },
    "theme": "editorial",
    "accent": "",
}


def sample_kit() -> dict:
    import copy

    return copy.deepcopy(SAMPLE_KIT)


def data_url_from_file(path: str, mime: str = "image/jpeg") -> str:
    import base64
    import os

    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        raw = f.read()
    return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")


def sample_kit_with_photo(path: str | None = None) -> dict:
    """The sample kit used by /api/sample and the sample artifacts."""
    import os

    k = sample_kit()
    if path is None:
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, "samples", "sample-portrait.jpg")
    k["profile"]["photo"] = data_url_from_file(path)
    return k

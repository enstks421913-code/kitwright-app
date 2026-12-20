"""Starting-point rate estimates for creator sponsorships.

Everything here is a transparent, deterministic formula with no external
data, so the creator can see exactly where a number came from and override it.

Formula
-------
    expected_views    = avg_views, or followers x platform view rate when
                        avg_views was left blank
    engagement_factor = clamp(engagement / 3.0, 0.75, 1.35)   # 3% = neutral
    rate              = round10(expected_views x CPM / 1000 x engagement_factor)
    floor             = per-format minimum (only applies to tiny accounts)
    UGC               = flat fee from the largest audience

CPMs are round *starting points* loosely anchored on commonly quoted
sponsored-content ranges (short-form video roughly $10-$25 per 1,000 views).
They are deliberately conservative, labelled as an estimate in the UI, and
meant to be replaced by the creator's own past-deal numbers.

The browser never re-implements this: the builder asks POST /api/estimate so
the server stays the single source of truth.
"""

from __future__ import annotations

import math

# key -> display name
PLATFORM_ALIASES = {
    "instagram": "instagram",
    "ig": "instagram",
    "tiktok": "tiktok",
    "tik tok": "tiktok",
    "youtube": "youtube",
    "yt": "youtube",
    "linkedin": "linkedin",
    "x": "x",
    "twitter": "x",
    "x / twitter": "x",
    "pinterest": "pinterest",
    "twitch": "twitch",
    "newsletter": "newsletter",
    "substack": "newsletter",
    "email": "newsletter",
    "podcast": "podcast",
    "blog": "blog",
}

# Fallback share of followers who see a typical post, when avgViews is blank.
VIEW_RATE = {
    "instagram": 0.30,
    "tiktok": 0.45,
    "youtube": 0.15,
    "linkedin": 0.25,
    "x": 0.15,
    "pinterest": 0.10,
    "twitch": 0.10,
    "newsletter": 0.42,
    "podcast": 0.35,
    "blog": 0.30,
    "other": 0.20,
}

# platform key -> list of (deliverable, description, cpm, view_multiplier, floor)
FORMATS = {
    "instagram": [
        ("Instagram Reel", "Dedicated 30–45s vertical video, 30-day usage", 25, 1.0, 100),
        ("Instagram Carousel", "4–6 slide photo story in feed", 25, 0.6, 75),
        ("Instagram Story Set", "3 frames with link sticker, 24h", 15, 0.35, 40),
    ],
    "tiktok": [
        ("TikTok Video", "Dedicated 21–34s video, organic posting", 20, 1.0, 100),
        ("TikTok Spark / Whitelisting", "Paid ad boosting rights, 30 days", 12, 1.0, 60),
    ],
    "youtube": [
        ("YouTube Dedicated Video", "Full-length dedicated video", 22, 1.0, 300),
        ("YouTube Integration", "60–90s dedicated segment in a video", 28, 0.6, 200),
        ("YouTube Short", "Dedicated vertical Short", 15, 0.6, 75),
    ],
    "linkedin": [
        ("LinkedIn Post", "Dedicated text + visual post", 30, 0.5, 150),
    ],
    "x": [
        ("X / Twitter Post", "Dedicated post or short thread", 12, 0.6, 50),
    ],
    "pinterest": [
        ("Pinterest Pin Set", "Dedicated idea pin or pin set", 12, 0.5, 60),
    ],
    "twitch": [
        ("Twitch Stream Integration", "60-minute stream segment", 10, 0.5, 100),
    ],
    "newsletter": [
        ("Newsletter Sponsorship", "Primary placement in one issue", 35, 0.45, 60),
    ],
    "podcast": [
        ("Podcast Mid-roll Read", "60s host-read mid-roll", 25, 0.8, 80),
    ],
    "blog": [
        ("Sponsored Article", "Dedicated post + social amplification", 20, 0.6, 100),
    ],
    "other": [
        ("Sponsored Post", "Dedicated sponsored post", 20, 0.8, 75),
    ],
}

MAX_ROWS = 8


def platform_key(name: str) -> str:
    n = (name or "").strip().lower()
    if n in PLATFORM_ALIASES:
        return PLATFORM_ALIASES[n]
    for k in PLATFORM_ALIASES:
        if k and k in n:
            return PLATFORM_ALIASES[k]
    return "other"


def round10(x: float) -> int:
    return int(math.floor(x / 10.0 + 0.5) * 10)


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def engagement_factor(engagement: float) -> float:
    if engagement <= 0:
        return 1.0
    return max(0.75, min(1.35, engagement / 3.0))


def _compact_short(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}".rstrip("0").rstrip(".") + "M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}".rstrip("0").rstrip(".") + "K"
    return f"{int(round(n))}"


def estimate_rates(kit: dict) -> list:
    """Return up to MAX_ROWS suggested rate rows for a normalised kit dict."""
    platforms = [p for p in (kit.get("platforms") or []) if _num(p.get("followers")) > 0 or _num(p.get("avgViews")) > 0]
    if not platforms:
        return []

    rows = []
    seen = set()

    def add(platform, fmt, expected_views, views_label, ef, engagement):
        deliverable, description, cpm, mult, floor = fmt
        key = deliverable.lower()
        if key in seen:
            return
        seen.add(key)
        raw = expected_views * mult * cpm / 1000.0 * ef
        price = max(floor, round10(raw))
        basis = (
            f"{views_label} x ${cpm} CPM"
            + (f" x {ef:.2f} engagement factor" if abs(ef - 1.0) > 0.001 else "")
            + f" = ${price:,}"
        )
        rows.append({
            "deliverable": deliverable,
            "description": description,
            "price": price,
            "basis": basis,
        })

    # Sort platforms: largest audience first
    platforms = sorted(platforms, key=lambda p: max(_num(p.get("followers")), _num(p.get("avgViews"))), reverse=True)

    for idx, p in enumerate(platforms):
        key = platform_key(p.get("name", ""))
        followers = _num(p.get("followers"))
        avg_views = _num(p.get("avgViews"))
        engagement = _num(p.get("engagement"))
        ef = engagement_factor(engagement)
        if avg_views > 0:
            expected = avg_views
            views_label = f"{_compact_short(expected)} avg views"
        else:
            expected = followers * VIEW_RATE.get(key, VIEW_RATE["other"])
            pct = int(round(VIEW_RATE.get(key, VIEW_RATE["other"]) * 100))
            views_label = f"est. {_compact_short(expected)} views ({pct}% of followers)"
        formats = list(FORMATS.get(key, FORMATS["other"]))
        # First (largest) platform gets its full format list; the rest one format.
        take = formats if idx == 0 else formats[:1]
        for fmt in take:
            if len(rows) >= MAX_ROWS - 1:
                break
            add(p, fmt, expected, views_label, ef, engagement)

    # Flat-fee UGC using the largest platform audience
    largest = max(_num(p.get("followers")) for p in platforms)
    if largest > 0 and len(rows) < MAX_ROWS:
        price = round10(max(150.0, min(1500.0, 0.0045 * largest + 80)))
        if "ugc video" not in seen:
            rows.append({
                "deliverable": "UGC Video (no posting)",
                "description": "Brand-owned content: script, shoot, edit, 2 revision rounds",
                "price": price,
                "basis": f"flat fee for a {_compact_short(largest)} audience = ${price:,}",
            })

    return rows[:MAX_ROWS]

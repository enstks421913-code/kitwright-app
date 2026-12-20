#!/usr/bin/env python3
"""Render edge-case kits to evidence/edge/*.jpg for visual inspection.

Cases: blank kit (free), minimal kit, maxed-out kit, 2 platforms + custom
accent (Midnight), and a free request for a Pro theme (must fall back to
Editorial and keep the watermark).

Run:  python3 tests/render_edge_cases.py
"""
import base64
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from kit import SAMPLE_KIT, normalize_kit, sample_kit_with_photo  # noqa: E402
from renderer import render_preview  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "edge")


def dump(name, kit, pro=True, dpi=96):
    prev = render_preview(normalize_kit(kit), pro=pro, dpi=dpi)
    for i, p in enumerate(prev["pages"]):
        data = base64.b64decode(p["src"].split(",", 1)[1])
        with open(os.path.join(OUT, f"{name}_p{i + 1}.jpg"), "wb") as f:
            f.write(data)
    print(f"  {name}: theme={prev['theme']['id']} pro={prev['pro']} pages={len(prev['pages'])}")


def main():
    os.makedirs(OUT, exist_ok=True)
    photo = sample_kit_with_photo()["profile"]["photo"]

    blank = {"profile": {}, "platforms": [], "audience": {"gender": {}, "ages": [], "locations": []},
             "rates": [], "packages": [], "brands": [], "testimonial": {}, "theme": "editorial"}
    dump("blank", blank, pro=False)

    minimal = {
        "profile": {"name": "Sam", "handle": "@sam", "title": "Food creator", "tagline": "Recipes for one.",
                    "bio": "Short bio.", "location": "Seoul", "email": "sam@example.com", "website": "", "cta": ""},
        "platforms": [{"name": "TikTok", "handle": "@sam", "followers": 5400, "avgViews": 0, "engagement": 9.2}],
        "audience": {}, "rates": [{"deliverable": "TikTok Video", "description": "", "price": 0}],
        "packages": [], "brands": [], "testimonial": {}, "theme": "editorial", "accent": "",
    }
    dump("minimal", minimal, pro=True)

    maxed = {
        "profile": {
            "name": "Alexandria Montgomery-Fitzgerald",
            "handle": "@alexandria.montgomery.official",
            "title": "Sustainable Travel, Slow Fashion & Wellness Creator and Podcast Host",
            "tagline": "I take my audience on long, slow journeys to places most people never think to look, and I help them pack less, buy better and stay longer.",
            "bio": ("Alexandria Montgomery-Fitzgerald is a sustainable travel creator and podcast host whose work has taken her across 41 countries "
                    "and into partnerships with global hospitality, outdoor and apparel brands. She is known for long-form documentary travel films, "
                    "deeply reported city guides and a podcast with more than 200 episodes. ") * 2,
            "location": "Lisbon, Portugal & Brooklyn, New York",
            "email": "partnerships@alexandriamontgomery.com",
            "website": "alexandriamontgomery.com",
            "cta": "Currently booking partnerships for Q2 and Q3 2027. Please include budget range, deliverables and usage expectations in your first email. Replies within 3 business days.",
            "photo": photo,
        },
        "platforms": [
            {"name": "Instagram", "handle": "@alexandria.montgomery.official", "followers": 1250000, "avgViews": 480000, "engagement": 4.2},
            {"name": "TikTok", "handle": "@alexmontgomerytravel", "followers": 2400000, "avgViews": 1100000, "engagement": 7.9},
            {"name": "YouTube", "handle": "@AlexandriaMontgomery", "followers": 880000, "avgViews": 210000, "engagement": 5.1},
            {"name": "LinkedIn", "handle": "@alexandria-montgomery", "followers": 95000, "avgViews": 31000, "engagement": 3.3},
        ],
        "audience": {
            "gender": {"women": 61, "men": 34, "other": 5},
            "ages": [{"label": "18-24", "pct": 31}, {"label": "25-34", "pct": 38}, {"label": "35-44", "pct": 19},
                     {"label": "45-54", "pct": 8}, {"label": "55+", "pct": 4}],
            "locations": [{"label": "United States", "pct": 42}, {"label": "United Kingdom", "pct": 13},
                          {"label": "Germany", "pct": 9}, {"label": "Australia", "pct": 7}, {"label": "Canada", "pct": 6}],
        },
        "rates": [
            {"deliverable": "Instagram Reel (dedicated + paid usage)", "description": "Dedicated 45-60s vertical film, 60-day paid usage, whitelisting included, exclusivity 14 days", "price": 12000},
            {"deliverable": "TikTok Video", "description": "Dedicated 34s video, organic posting", "price": 22000},
            {"deliverable": "YouTube Dedicated Video", "description": "Full-length dedicated documentary-style video, 90-day usage", "price": 18500},
            {"deliverable": "YouTube Integration", "description": "60-90s dedicated segment in a video", "price": 9500},
            {"deliverable": "Instagram Carousel", "description": "6-8 slide photo story in feed", "price": 4200},
            {"deliverable": "Instagram Story Set", "description": "3 frames with link sticker, 24h", "price": 2100},
            {"deliverable": "Newsletter Sponsorship", "description": "Primary placement in one issue", "price": 3200},
            {"deliverable": "UGC Video (no posting)", "description": "Brand-owned content: script, shoot, edit, 2 revision rounds", "price": 4000},
        ],
        "packages": [
            {"name": "The Explorer", "price": 19000, "includes": ["1 Instagram Reel + 3 Stories", "1 TikTok video", "30-day usage rights", "Link in bio 72 hours", "Raw footage delivery"], "note": "Best for launches and seasonal campaigns."},
            {"name": "The Storyteller Deluxe", "price": 42000, "includes": ["2 Reels, 2 TikToks, 1 YouTube integration", "6 Stories", "60-day paid usage rights", "Exclusivity in category 30 days", "Event coverage"], "note": "Most booked: a full month of sponsored storytelling across platforms."},
            {"name": "The Partner", "price": 85000, "includes": ["90-day ambassador retainer", "3 Reels, 3 TikToks, 2 YouTube integrations", "4 dedicated Story days", "Event or shoot-day coverage", "Quarterly performance report"], "note": "For ongoing ambassador programs."},
        ],
        "brands": ["National Geographic", "Patagonia", "Airbnb", "Aesop", "Visit Norway", "Qantas", "Allbirds",
                   "The North Face", "Marriott Bonvoy", "Oatly", "Calm", "Everlane"],
        "testimonial": {"quote": "Alexandria delivered the most thoughtful campaign we have run in five years. Her storytelling moved product in three regions at once and she handled every detail with total professionalism from pitch to report.",
                        "author": "Charlotte Whitmore-Pemberton", "role": "Global Partnerships Director, Northwind Travel Co."},
        "theme": "editorial", "accent": "",
    }
    dump("maxed", maxed, pro=True)

    two = {
        "profile": sample_kit_with_photo()["profile"],
        "platforms": SAMPLE_KIT["platforms"][:2],
        "audience": {"gender": {"women": 70, "men": 30, "other": 0},
                     "ages": SAMPLE_KIT["audience"]["ages"][:3],
                     "locations": SAMPLE_KIT["audience"]["locations"][:2]},
        "rates": SAMPLE_KIT["rates"][:2], "packages": [], "brands": SAMPLE_KIT["brands"][:3],
        "testimonial": SAMPLE_KIT["testimonial"], "theme": "midnight", "accent": "#FF7A59",
    }
    dump("two_accent", two, pro=True)

    k = sample_kit_with_photo()
    k["theme"] = "midnight"
    k["accent"] = "#FF00FF"
    dump("free_locked_theme", k, pro=False)


if __name__ == "__main__":
    main()

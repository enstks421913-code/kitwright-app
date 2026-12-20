#!/usr/bin/env python3
"""Build the static sample artifacts that ship with the site.

    python3 tools/make_sample.py

Outputs
-------
samples/sample-kit.json                  sample kit payload (no photo inline)
samples/sample-media-kit-<theme>.pdf     watermark-free sample PDFs (4 themes)
static/img/sample-cover.jpg              landing hero / builder showcase
static/img/sample-audience.jpg
static/img/sample-rates.jpg
static/img/theme-<id>.jpg                theme picker thumbnails
static/img/og.jpg                        1200x630 social share card
evidence/sample/*.jpg                    proof renders of every theme + free tier
"""
import io
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import normalize_kit, sample_kit_with_photo  # noqa: E402
from renderer import build_pdf, rasterize, theme_for  # noqa: E402
from themes import THEMES  # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
IMG = os.path.join(ROOT, "static", "img")
EVID = os.path.join(ROOT, "evidence", "sample")
FONTS = os.path.join(ROOT, "static", "fonts")


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print("  wrote", os.path.relpath(path, ROOT), f"{len(data) // 1024} KB")


def save_jpeg(path, raw):
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88, optimize=True)
    write(path, buf.getvalue())
    return im


def build_og(cover_img):
    W, H = 1200, 630
    bg = (246, 241, 231)
    ink = (29, 27, 22)
    accent = (191, 71, 43)
    soft = (78, 73, 63)
    card = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(card)
    # right: cover mock
    ch = 600
    cw = int(ch * 612 / 792)
    cov = cover_img.resize((cw, ch), Image.LANCZOS)
    cx, cy = W - cw - 64, (H - ch) // 2 + 6
    sh = Image.new("RGB", (cw, ch), (225, 215, 198))
    card.paste(sh, (cx + 12, cy + 12))
    card.paste(cov, (cx, cy))
    d.rectangle((cx, cy, cx + cw, cy + ch), outline=(216, 207, 189), width=1)
    # left: brand + text
    x = 68
    f_serif_big = ImageFont.truetype(os.path.join(FONTS, "InstrumentSerif-Regular.ttf"), 86)
    f_serif = ImageFont.truetype(os.path.join(FONTS, "InstrumentSerif-Italic.ttf"), 44)
    f_mono = ImageFont.truetype(os.path.join(FONTS, "IBMPlexMono-Medium.ttf"), 17)
    f_sans = ImageFont.truetype(os.path.join(FONTS, "Inter-Regular.ttf"), 22)
    d.rectangle((x, 74, x + 10, 84), fill=accent)
    d.text((x + 20, 66), "KITWRIGHT  /  MEDIA KIT GENERATOR", font=f_mono, fill=soft)
    d.text((x, 118), "Kitwright", font=f_serif_big, fill=ink)
    d.text((x, 232), "Media kits & rate cards", font=f_serif, fill=accent)
    d.text((x, 286), "that look like an agency made them.", font=f_serif, fill=accent)
    d.text((x, 372), "Type your numbers. Get a 3-page," , font=f_sans, fill=soft)
    d.text((x, 402), "print-ready PDF in three minutes.", font=f_sans, fill=soft)
    d.rectangle((x, 470, x + 266, 526), fill=accent)
    d.text((x + 24, 486), "Free to try. No sign-up.", font=f_sans, fill=(255, 249, 242))
    d.text((x, 566), "Four studio themes  ·  Smarter rate estimates  ·  Yours forever", font=f_mono, fill=soft)
    buf = io.BytesIO()
    card.save(buf, "JPEG", quality=90, optimize=True)
    write(os.path.join(IMG, "og.jpg"), buf.getvalue())


def main():
    base = normalize_kit(sample_kit_with_photo())
    os.makedirs(SAMPLES, exist_ok=True)

    # JSON payload (photo omitted to keep the file small; the app injects it)
    payload = sample_kit_with_photo()
    payload["profile"]["photo"] = ""
    write(os.path.join(SAMPLES, "sample-kit.json"), json.dumps(payload, ensure_ascii=False, indent=2).encode())

    cover_img = None
    for theme_id, theme in THEMES.items():
        kit = dict(base)
        kit["theme"] = theme_id
        pdf = build_pdf(kit, pro=True)
        write(os.path.join(SAMPLES, f"sample-media-kit-{theme_id}.pdf"), pdf)
        pages = rasterize(pdf, dpi=112, fmt="png")
        for i, pg in enumerate(pages):
            if theme_id == "editorial":
                save_jpeg(os.path.join(EVID, f"pro-{theme_id}-p{i + 1}.jpg"), pg["bytes"])
            else:
                save_jpeg(os.path.join(EVID, f"pro-{theme_id}-p{i + 1}.jpg"), pg["bytes"])
        if theme_id == "editorial":
            jpgs = rasterize(pdf, dpi=110, fmt="jpeg", quality=84)
            for i, pg in enumerate(jpgs):
                name = ("sample-cover.jpg", "sample-audience.jpg", "sample-rates.jpg")[i]
                write(os.path.join(IMG, name), pg["bytes"])
            cover_img = Image.open(os.path.join(IMG, "sample-cover.jpg")).convert("RGB")
        # theme thumbnail at reduced size
        thumb = rasterize(pdf, pages=[0], dpi=76, fmt="jpeg", quality=84)[0]["bytes"]
        write(os.path.join(IMG, f"theme-{theme_id}.jpg"), thumb)
        print("  theme", theme_id, "done")

    # free tier samples (watermarked)
    kit = dict(base)
    kit["theme"] = "editorial"
    free_pdf = build_pdf(kit, pro=False)
    write(os.path.join(SAMPLES, "sample-media-kit-free-preview.pdf"), free_pdf)
    for i, pg in enumerate(rasterize(free_pdf, dpi=118, fmt="png")):
        save_jpeg(os.path.join(EVID, f"free-p{i + 1}.jpg"), pg["bytes"])

    build_og(cover_img)


if __name__ == "__main__":
    main()

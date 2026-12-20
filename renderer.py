"""Kitwright PDF renderer.

Draws a three-page, US-Letter media kit + rate card with ReportLab, driven
entirely by the theme tokens in ``themes.py``:

    page 1  Cover        profile, headline stats, bio, contact card
    page 2  Audience     platform cards, age / gender / location panel
    page 3  Rates        rate card, packages, partners, testimonial, CTA bar

Everything is vector text (fonts embedded from ``static/fonts``) except an
optional circular/arch photo, which is pre-masked with Pillow and composited
onto the theme background. Preview images are rasterised from the very same
PDF with PyMuPDF, so what the builder shows is what the visitor downloads.
"""

from __future__ import annotations

import base64
import datetime
import io
import math
import os
import re

from PIL import Image, ImageDraw, ImageOps
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

import pymupdf as fitz

from kit import compact, initials, money, totals
from themes import DEFAULT_THEME, THEMES

PAGE_W, PAGE_H = 612.0, 792.0
M = 48.0
CONTENT_W = PAGE_W - 2 * M  # 516
TOTAL_PAGES = 3

APP_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(APP_DIR, "static", "fonts")

FONT_FILES = {
    "InstrumentSerif": "InstrumentSerif-Regular.ttf",
    "InstrumentSerif-Italic": "InstrumentSerif-Italic.ttf",
    "DMSerifDisplay": "DMSerifDisplay-Regular.ttf",
    "DMSerifDisplay-Italic": "DMSerifDisplay-Italic.ttf",
    "ArchivoBlack": "ArchivoBlack-Regular.ttf",
    "SpaceGrotesk-Medium": "SpaceGrotesk-Medium.ttf",
    "SpaceGrotesk-Bold": "SpaceGrotesk-Bold.ttf",
    "Inter": "Inter-Regular.ttf",
    "Inter-Medium": "Inter-Medium.ttf",
    "Inter-SemiBold": "Inter-SemiBold.ttf",
    "Inter-Bold": "Inter-Bold.ttf",
    "PlexMono": "IBMPlexMono-Regular.ttf",
    "PlexMono-Medium": "IBMPlexMono-Medium.ttf",
}

_fonts_ready = False


def register_fonts():
    global _fonts_ready
    if _fonts_ready:
        return
    registered = set(pdfmetrics.getRegisteredFontNames())
    for name, fname in FONT_FILES.items():
        if name in registered:
            continue
        path = os.path.join(FONT_DIR, fname)
        if not os.path.exists(path):
            raise RuntimeError(f"Missing bundled font: {path}")
        pdfmetrics.registerFont(TTFont(name, path))
    _fonts_ready = True


# --------------------------------------------------------------- colour utils
def _rgb(hexstr):
    h = hexstr.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix(hex_a, hex_b, weight_b):
    """Blend two hex colours; weight_b=0 -> a, 1 -> b."""
    ra, ga, ba = _rgb(hex_a)
    rb, gb, bb = _rgb(hex_b)
    r = round(ra + (rb - ra) * weight_b)
    g = round(ga + (gb - ga) * weight_b)
    b = round(ba + (bb - ba) * weight_b)
    return f"#{r:02X}{g:02X}{b:02X}"


def luminance(hexstr):
    r, g, b = [c / 255.0 for c in _rgb(hexstr)]

    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def resolve_theme(kit: dict, pro: bool) -> dict:
    theme_id = kit.get("theme") if kit.get("theme") in THEMES else DEFAULT_THEME
    t = dict(THEMES[theme_id])
    if t["pro"] and not pro:
        t = dict(THEMES[DEFAULT_THEME])
    accent = kit.get("accent") or ""
    if accent and pro:
        a = accent.upper()
        t["accent"] = a
        t["accent_soft"] = mix(t["bg"], a, 0.16)
        t["on_accent"] = "#0E140A" if luminance(a) > 0.5 else "#FFFFFF"
    return t


# --------------------------------------------------------------- text helpers
def sw(text, font, size, cs=0.0):
    if not text:
        return 0.0
    return pdfmetrics.stringWidth(text, font, size) + cs * max(0, len(text) - 1)


def wrap_text(text, font, size, max_w, max_lines=99, cs=0.0):
    text = " ".join((text or "").split())
    if not text:
        return []
    words = text.split(" ")
    chopped = []
    for w in words:
        while len(w) > 1 and sw(w, font, size, cs) > max_w:
            k = len(w)
            while k > 1 and sw(w[:k] + "-", font, size, cs) > max_w:
                k -= 1
            chopped.append(w[:k] + "-")
            w = w[k:]
        chopped.append(w)
    lines = []
    cur = ""
    for w in chopped:
        if not cur:
            cur = w
        elif sw(cur + " " + w, font, size, cs) <= max_w:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and sw(last + "\u2026", font, size, cs) > max_w:
            last = last[:-1]
        lines[-1] = last.rstrip() + "\u2026"
    return lines


def fit_text(text, font, size, max_w, cs=0.0):
    if sw(text, font, size, cs) <= max_w:
        return text
    t = text
    while t and sw(t + "\u2026", font, size, cs) > max_w:
        t = t[:-1]
    return t.rstrip() + "\u2026"


def fit_size(text, font, size, max_w, min_size=8, cs=0.0):
    s = float(size)
    while s > min_size and sw(text, font, s, cs) > max_w:
        s -= 0.5
    return s


def text(c, x, y, s, font, size, color, cs=0.0, align="left"):
    if not s:
        return
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    if align == "right":
        c.drawRightString(x, y, s, charSpace=cs)
    elif align == "center":
        c.drawCentredString(x, y, s, charSpace=cs)
    else:
        c.drawString(x, y, s, charSpace=cs)


def label(c, x, y, s, font, size, color, cs=1.2, align="left"):
    text(c, x, y, (s or "").upper(), font, size, color, cs=cs, align=align)


def rule(c, x1, y, x2, color, lw=0.7, dash=None):
    c.saveState()
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(lw)
    if dash:
        c.setDash(dash)
    c.line(x1, y, x2, y)
    c.restoreState()


def panel(c, x, y, w, h, r, fill, stroke=None, lw=0.8):
    c.saveState()
    c.setFillColor(HexColor(fill))
    if stroke:
        c.setStrokeColor(HexColor(stroke))
        c.setLineWidth(lw)
    c.roundRect(x, y, w, h, r, stroke=1 if stroke else 0, fill=1)
    c.restoreState()


def pill(c, x, y, s, font, size, ink, fill=None, stroke=None, padx=8.5, h=20.0, cs=0.4, r=None, align="left"):
    """Draw a pill with text; returns its width. y = bottom of pill."""
    w = sw(s, font, size, cs) + padx * 2
    rx = r if r is not None else h / 2.0
    c.saveState()
    if fill:
        c.setFillColor(HexColor(fill))
    if stroke:
        c.setStrokeColor(HexColor(stroke))
        c.setLineWidth(0.7)
    c.roundRect(x, y, w, h, rx, stroke=1 if stroke else 0, fill=1 if fill else 0)
    c.restoreState()
    text(c, x + padx, y + (h - size * 0.72) / 2.0, s, font, size, ink, cs=cs)
    return w


# --------------------------------------------------------------- photo helpers
def _decode_photo(data_url):
    if not data_url:
        return None
    m = re.match(r"^data:image/(png|jpe?g|webp);base64,(.+)$", data_url, re.S)
    if not m:
        return None
    try:
        raw = base64.b64decode(m.group(2), validate=False)
        if len(raw) > 400_000:
            return None
        img = Image.open(io.BytesIO(raw))
        img.load()
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            bg = Image.new("RGB", img.size, (245, 240, 232))
            bg.paste(img, mask=img.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
        return img
    except Exception:
        return None


def _mask_shape(w, h, shape, ss=3):
    W, H = w * ss, h * ss
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    if shape == "circle":
        d.ellipse((0, 0, W - 1, H - 1), fill=255)
    elif shape == "arch":
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=W // 2, fill=255, corners=(True, True, False, False))
    elif shape == "square":
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=int(W * 0.025), fill=255)
    else:  # round
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=int(min(W, H) * 0.11), fill=255)
    return m.resize((w, h), Image.LANCZOS)


def _shaped_photo(data_url, shape, w_pt, h_pt, bg_hex, scale=2.4):
    """Return an ImageReader of the photo cropped to w_pt x h_pt and masked."""
    img = _decode_photo(data_url)
    if img is None:
        return None
    w_px = max(32, int(w_pt * scale))
    h_px = max(32, int(h_pt * scale))
    img = ImageOps.fit(img, (w_px, h_px), Image.LANCZOS, centering=(0.5, 0.42))
    mask = _mask_shape(w_px, h_px, shape)
    base = Image.new("RGB", (w_px, h_px), _rgb(bg_hex))
    base.paste(img, (0, 0), mask)
    buf = io.BytesIO()
    base.save(buf, format="JPEG", quality=88, optimize=True)
    buf.seek(0)
    return ImageReader(buf)


def _shape_path(c, x, y, w, h, shape):
    p = c.beginPath()
    if shape == "circle":
        p.ellipse(x, y, x + w, y + h)
    elif shape == "arch":
        p.roundRect(x, y, w, h, w / 2.0)
        # square off the bottom: overdraw not needed, arch via roundRect clips only top
        # because radius == w/2 makes bottom corners overlap; draw manually instead
    elif shape == "square":
        p.roundRect(x, y, w, h, w * 0.025)
    else:
        p.roundRect(x, y, w, h, min(w, h) * 0.11)
    return p


def _arch_path(c, x, y, w, h):
    p = c.beginPath()
    r = w / 2.0
    p.moveTo(x, y)
    p.lineTo(x, y + h - r)
    p.arcTo(x, y + h - 2 * r, x + w, y + h, startAng=180, extent=-180)
    p.lineTo(x + w, y)
    p.close()
    return p


def _fill_shape(c, path, color):
    c.saveState()
    c.setFillColor(HexColor(color))
    c.drawPath(path, stroke=0, fill=1)
    c.restoreState()


def _draw_portrait(c, t, kit, box, shape):
    """Draw uploaded photo, or a designed monogram block if there is none."""
    x, y, w, h = box
    prof = kit["profile"]
    bg = t["bg"]
    reader = _shaped_photo(prof.get("photo"), shape, w, h, bg)
    if shape == "arch":
        path = _arch_path(c, x, y, w, h)
    else:
        path = _shape_path(c, x, y, w, h, shape)
    if reader is not None:
        c.saveState()
        c.clipPath(path, stroke=0, fill=0)
        c.drawImage(reader, x, y, w, h, mask=None)
        c.restoreState()
        return
    # ---- monogram
    _fill_shape(c, path, t["panel"])
    c.saveState()
    c.setStrokeColor(HexColor(t["panel_line"]))
    c.setLineWidth(1.0)
    c.drawPath(path, stroke=1, fill=0)
    c.restoreState()
    mono = initials(prof.get("name") or "Kitwright")
    font = t["display"]
    size = min(w, h) * (0.34 if font != "ArchivoBlack" else 0.26)
    if font == "DMSerifDisplay":
        size *= 1.05
    if shape != "arch":
        size = min(size, w * 0.52)
    else:
        size = min(size, w * 0.5)
    # keep the monogram inside the visible part (for arch, shift down slightly)
    ty = y + h * 0.5 - size * 0.35 if shape != "arch" else y + h * 0.46 - size * 0.35
    text(c, x + w / 2.0, ty, mono, font, size, t["accent"], cs=0.0, align="center")


# --------------------------------------------------------------- shared chrome
def _bg(c, t):
    c.setFillColor(HexColor(t["bg"]))
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)


def _header(c, t, kit, year, reserve_right=0.0):
    prof = kit["profile"]
    # accent square + label
    c.saveState()
    c.setFillColor(HexColor(t["accent"]))
    c.rect(M, 739, 6, 6, stroke=0, fill=1)
    c.restoreState()
    label(c, M + 12, 739.5, f"Media kit / {year}", t["mono_med"], 7.4, t["ink_soft"], cs=1.35)
    right = (prof.get("handle") or prof.get("website") or "").upper()
    if right:
        right = fit_text(right, t["mono"], 7.4, CONTENT_W - 220 - reserve_right, cs=1.2)
        text(c, PAGE_W - M - reserve_right, 739.5, right, t["mono"], 7.4, t["muted"], cs=1.2, align="right")
    rule(c, M, 730, PAGE_W - M, t["line"], 0.7)


def _footer(c, t, kit, page_no, pro):
    y = 34.0
    rule(c, M, y + 12, PAGE_W - M, t["line"], 0.6)
    name = (kit["profile"].get("name") or "Media kit").upper()
    if pro:
        left = fit_text(f"{name}  /  MEDIA KIT", t["mono"], 6.8, 300, cs=1.1)
        text(c, M, y, left, t["mono"], 6.8, t["muted"], cs=1.1)
        text(c, PAGE_W - M, y, f"{page_no:02d} / {TOTAL_PAGES:02d}", t["mono_med"], 7.2, t["ink_soft"], cs=1.0, align="right")
    else:
        text(c, M, y, "PREVIEW", t["mono_med"], 7.2, t["accent"], cs=1.4)
        text(c, PAGE_W / 2.0, y, "Made with Kitwright  \u2014  remove this watermark with Pro", t["mono"], 7.0, t["muted"], align="center")
        text(c, PAGE_W - M, y, f"{page_no:02d} / {TOTAL_PAGES:02d}", t["mono_med"], 7.2, t["ink_soft"], cs=1.0, align="right")


def _preview_tape(c, t):
    """Diagonal PREVIEW COPY ribbon across the top-right corner (free exports)."""
    c.saveState()
    c.translate(PAGE_W - 76, PAGE_H - 76)
    c.rotate(-45)
    c.setFillColor(HexColor(t["accent"]))
    c.rect(-128, -13, 256, 26, stroke=0, fill=1)
    c.restoreState()
    c.saveState()
    c.translate(PAGE_W - 76, PAGE_H - 76)
    c.rotate(-45)
    text(c, 0, -2.9, "PREVIEW COPY", t["mono_med"], 8.4, t["on_accent"], cs=2.4, align="center")
    c.restoreState()


def _section_title(c, t, eyebrow, title, y_eyebrow=701.0, y_title=659.0, size=44.0):
    label(c, M, y_eyebrow, eyebrow, t["mono_med"], 7.8, t["accent"], cs=1.5)
    txt = title.upper() if t["display_case"] == "upper" else title
    if t["display"] == "ArchivoBlack":
        size = min(size, 34.0)
    elif t["display"] == "SpaceGrotesk-Bold":
        size = min(size, 38.0)
    size = fit_size(txt, t["display"], size, CONTENT_W, 22.0)
    text(c, M, y_title, txt, t["display"], size, t["ink"], cs=0.0)


# =============================================================== PAGE 1 · COVER
def _page_cover(c, t, kit, pro, year):
    prof = kit["profile"]
    m = totals(kit)
    _bg(c, t)

    # theme backdrop flourishes
    if t["motif"] == "circle":
        c.saveState()
        c.setFillColor(HexColor(mix(t["bg"], t["accent"], 0.10)))
        c.circle(560, 110, 150, stroke=0, fill=1)
        c.restoreState()
    elif t["motif"] == "orbit":
        c.saveState()
        c.setStrokeColor(HexColor(mix(t["bg"], t["accent2"], 0.45)))
        c.setLineWidth(1.2)
        c.circle(524, 712, 168, stroke=1, fill=0)
        c.restoreState()
    elif t["motif"] == "square":
        c.saveState()
        c.setFillColor(HexColor(t["accent"]))
        c.rect(0, PAGE_H - 10, PAGE_W, 10, stroke=0, fill=1)
        c.restoreState()
    elif t["motif"] == "arch":
        # faint oversize accent circle peeking from the bottom-left corner
        c.saveState()
        c.setStrokeColor(HexColor(mix(t["bg"], t["accent"], 0.30)))
        c.setLineWidth(1.0)
        c.circle(-36, 26, 168, stroke=1, fill=0)
        c.restoreState()

    _header(c, t, kit, year, reserve_right=0.0 if pro else 96.0)
    if t["motif"] == "arch":
        px, py, pw, ph = 402.0, 502.0, 162.0, 210.0
        # risograph offset shape behind
        _fill_shape(c, _arch_path(c, px + 9, py - 9, pw, ph), t["accent"])
        _draw_portrait(c, t, kit, (px, py, pw, ph), "arch")
    elif t["motif"] == "orbit":
        px, py, pw, ph = 402.0, 502.0, 162.0, 210.0
        _draw_portrait(c, t, kit, (px, py, pw, ph), "round")
        # corner brackets
        c.saveState()
        c.setStrokeColor(HexColor(t["accent"]))
        c.setLineWidth(1.6)
        o = 9.0
        L = 18.0
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            cx = px - o if sx == 1 else px + pw + o
            cy = py - o if sy == 1 else py + ph + o
            c.line(cx, cy, cx + sx * L, cy)
            c.line(cx, cy, cx, cy + sy * L)
        c.restoreState()
    elif t["motif"] == "circle":
        raise_ = 0.0
        px, py, pd = 393.0, 508.0, 182.0
        c.saveState()
        c.setFillColor(HexColor(t["accent_soft"]))
        c.circle(px + pd / 2 + 8, py + pd / 2 - 8, pd / 2, stroke=0, fill=1)
        c.restoreState()
        _draw_portrait(c, t, kit, (px, py, pd, pd), "circle")
    else:  # square
        px, py, pw, ph = 402.0, 512.0, 162.0, 196.0
        c.saveState()
        c.setFillColor(HexColor(t["accent"]))
        c.rect(px, py - 12, pw, 8, stroke=0, fill=1)
        c.restoreState()
        _draw_portrait(c, t, kit, (px, py, pw, ph), "square")

    # ---- left column: eyebrow, name, rule, tagline, handle/location
    colx, colw = M, 330.0
    eyebrow = (prof.get("title") or "Creator media kit").upper()
    eyebrow = fit_text(eyebrow, t["mono_med"], 8.0, colw, cs=1.4)
    label(c, colx, 684.0, eyebrow, t["mono_med"], 8.0, t["accent"], cs=1.4)

    name = prof.get("name") or "Your Name"
    name_disp = name.upper() if t["display_case"] == "upper" else name
    nsize = 66.0
    if t["display"] == "ArchivoBlack":
        nsize = 44.0
    elif t["display"] == "SpaceGrotesk-Bold":
        nsize = 52.0
    elif t["display"] == "DMSerifDisplay":
        nsize = 56.0
    min_ns = 26.0
    while nsize > min_ns:
        trial = wrap_text(name_disp, t["display"], nsize, colw)
        if len(trial) <= 2:
            break
        nsize -= 2.0
    nlines = wrap_text(name_disp, t["display"], nsize, colw, max_lines=2)
    leading = nsize * (0.98 if t["display"] in ("InstrumentSerif", "DMSerifDisplay") else 1.02)
    y = 684.0 - 14.0 - nsize * 0.72
    for ln in nlines:
        ys = y
        text(c, colx, ys, ln, t["display"], nsize, t["ink"])
        y -= leading
    last_baseline = y + leading

    # accent rule
    ry = last_baseline - 15.0
    c.saveState()
    c.setFillColor(HexColor(t["accent"]))
    c.rect(colx, ry, 42, 3.0, stroke=0, fill=1)
    c.restoreState()

    # tagline
    tag_font, tag_size, tag_lead = {
        "editorial": ("InstrumentSerif-Italic", 19.5, 24.0),
        "midnight": ("SpaceGrotesk-Medium", 13.5, 18.5),
        "blush": ("DMSerifDisplay-Italic", 17.0, 21.5),
        "mint": ("SpaceGrotesk-Medium", 13.0, 18.0),
    }[t["id"]]
    ty = ry - 20.0
    if prof.get("tagline"):
        tlines = wrap_text(prof["tagline"], tag_font, tag_size, colw, max_lines=3)
        for ln in tlines:
            text(c, colx, ty, ln, tag_font, tag_size, t["ink_soft"])
            ty -= tag_lead
        ty += tag_lead
    # handle / location
    hy = min(ty - 16.0, 474.0)
    bits = []
    if prof.get("handle"):
        bits.append(prof["handle"])
    if prof.get("location"):
        bits.append(prof["location"])
    if bits:
        hstr = fit_text("  \u00b7  ".join(bits), t["mono"], 8.2, colw, cs=0.6)
        text(c, colx, hy, hstr, t["mono"], 8.2, t["muted"], cs=0.6)

    # ---- stats band
    band_top, band_bot = 450.0, 372.0
    rule(c, M, band_top, PAGE_W - M, t["line"], 0.8)
    rule(c, M, band_bot, PAGE_W - M, t["line"], 0.8)
    stats = [
        ("TOTAL REACH", compact(m["totalReach"]) if m["totalReach"] else "\u2014"),
        ("AVG. ENGAGEMENT", f"{m['engagement']:.1f}%" if m["engagement"] else "\u2014"),
        ("AVG. VIEWS / POST", compact(m["avgViews"]) if m["avgViews"] else "\u2014"),
    ]
    cw = CONTENT_W / 3.0
    for i, (lbl, val) in enumerate(stats):
        cx = M + i * cw + (0.0 if i == 0 else 16.0)
        if i > 0:
            c.saveState()
            c.setStrokeColor(HexColor(t["line"]))
            c.setLineWidth(0.7)
            c.line(M + i * cw, band_bot + 10, M + i * cw, band_top - 10)
            c.restoreState()
        label(c, cx, band_top - 24.0, lbl, t["mono"], 7.2, t["muted"], cs=1.3)
        vsize = 40.0 if t["display"] not in ("ArchivoBlack", "SpaceGrotesk-Bold") else 33.0
        vsize = fit_size(val, t["display"], vsize, cw - 30.0, 22.0)
        text(c, cx, band_bot + 20.0, val, t["display"], vsize, t["ink"])

    # ---- lower left: about + platform chips
    ly = 338.0
    if prof.get("bio"):
        label(c, colx, ly, "About", t["mono_med"], 7.2, t["accent"], cs=1.4)
        ly -= 18.0
        blines = wrap_text(prof["bio"], t["sans"], 9.7, colw, max_lines=7)
        for ln in blines:
            text(c, colx, ly, ln, t["sans"], 9.7, t["ink_soft"])
            ly -= 14.9
        ly -= 6.0
    platforms = kit.get("platforms") or []
    if platforms:
        ly -= 10.0
        label(c, colx, ly, "Platforms", t["mono_med"], 7.2, t["accent"], cs=1.4)
        ly -= 28.0
        cx = colx
        for p in platforms:
            s = f"{p['name']}  \u00b7  {compact(p['followers'])}"
            pw_pill = sw(s, t["sans_semi"], 8.0, 0.3) + 17.0
            if cx + pw_pill > colx + colw and cx > colx:
                cx = colx
                ly -= 26.0
            pill(c, cx, ly, fit_text(s, t["sans_semi"], 8.0, colw - 17.0, cs=0.3), t["sans_semi"], 8.0, t["ink"],
                 fill=t["panel"], stroke=t["panel_line"], padx=8.5, h=20.0, cs=0.3)
            cx += pw_pill + 6.0

    # ---- lower right: contact card
    has_contact = any(prof.get(k) for k in ("email", "website", "location")) or prof.get("cta")
    if has_contact:
        cx0, cy0, cw0, ch0 = 402.0, 126.0, 162.0, band_bot - 14.0 - 126.0
        panel(c, cx0, cy0, cw0, ch0, t["card_radius"], t["panel"], t["panel_line"], 0.8)
        pad = 14.0
        ix = cx0 + pad
        iw = cw0 - 2 * pad
        yy = cy0 + ch0 - pad - 6.0
        label(c, ix, yy, "Contact", t["mono_med"], 7.0, t["accent"], cs=1.3)
        yy -= 15.0
        if prof.get("email"):
            for ln in wrap_text(prof["email"], t["sans_semi"], 8.4, iw, max_lines=2):
                text(c, ix, yy, ln, t["sans_semi"], 8.4, t["ink"])
                yy -= 11.5
            yy -= 1.5
        if prof.get("website"):
            text(c, ix, yy, fit_text(prof["website"], t["sans_med"], 8.2, iw), t["sans_med"], 8.2, t["ink_soft"])
            yy -= 12.0
        if prof.get("location"):
            text(c, ix, yy, fit_text(prof["location"], t["sans"], 8.2, iw), t["sans"], 8.2, t["muted"])
            yy -= 12.0
        if prof.get("cta"):
            # pinned to the bottom of the card
            clines = wrap_text(prof["cta"], t["sans"], 8.2, iw, max_lines=4)
            block_h = 12.0 + len(clines) * 11.8
            by = cy0 + pad + block_h - 11.8
            rule(c, ix, by + 13.5, ix + iw, t["panel_line"], 0.7)
            label(c, ix, by + 12.0, "Currently", t["mono_med"], 6.8, t["accent"], cs=1.2)
            by -= 4.0
            for ln in clines:
                text(c, ix, by, ln, t["sans"], 8.2, t["ink_soft"])
                by -= 11.8

    _footer(c, t, kit, 1, pro)
    if not pro:
        _preview_tape(c, t)


# ============================================================ PAGE 2 · AUDIENCE
def _platform_card(c, t, p, x, y, w, h):
    compact_card = w < 150
    mid_card = 150 <= w < 300
    panel(c, x, y, w, h, t["card_radius"], t["panel"], t["panel_line"], 0.8)
    pad = 11.0 if compact_card else 13.0
    ix = x + pad
    iw = w - 2 * pad

    # badge
    bs = 20.0 if compact_card else 22.0
    by = y + h - pad - bs
    c.saveState()
    c.setFillColor(HexColor(t["accent"]))
    c.roundRect(ix, by, bs, bs, bs * 0.28, stroke=0, fill=1)
    c.restoreState()
    text(c, ix + bs / 2.0, by + bs * 0.28, (p["name"][:1] or "P").upper(), t["sans_bold"], 9.5, t["on_accent"], align="center")

    if w >= 300:
        # hero card (1 platform): title block left, stats right
        text(c, ix + bs + 10, by + 6.5, fit_text(p["name"], t["sans_semi"], 12.5, iw - bs - 100, cs=0.2), t["sans_semi"], 12.5, t["ink"], cs=0.2)
        if p.get("handle"):
            text(c, ix + bs + 10, by - 5.5, fit_text(p["handle"], t["mono"], 7.2, iw - bs - 100), t["mono"], 7.2, t["muted"])
        # followers big on the right
        fv = compact(p["followers"])
        fsize = fit_size(fv, t["display"], 40.0 if t["display"] != "ArchivoBlack" else 32.0, 150.0, 22.0)
        text(c, x + w - pad, y + h - pad - 27.0, fv, t["display"], fsize, t["ink"], align="right")
        label(c, x + w - pad, y + h - pad - 40.0, "Followers", t["mono"], 6.8, t["muted"], cs=1.2, align="right")
        # bottom row: engagement + views + bar
        rowy = y + 28.0
        eng_txt = f"{p['engagement']:.1f}%" if p.get("engagement") else "\u2014"
        text(c, ix, rowy + 6.0, eng_txt, t["sans_semi"], 10.5, t["ink"])
        label(c, ix + sw(eng_txt, t["sans_semi"], 10.5) + 6.0, rowy + 6.0, "engagement", t["mono"], 6.8, t["muted"], cs=1.0)
        vtxt = f"{compact(p['avgViews'])} avg views" if p.get("avgViews") else "avg views \u2014"
        text(c, ix + iw * 0.48, rowy + 6.0, vtxt, t["sans_semi"], 9.6, t["ink"])
        # engagement bar (0-10% scale)
        _eng_bar(c, t, ix, y + 14.0, iw, p.get("engagement") or 0.0)
        return

    # compact & mid cards
    nsize = 11.2 if compact_card else 12.4
    ty = y + h - pad - bs - 15.0
    text(c, ix, ty, fit_text(p["name"], t["sans_semi"], nsize, iw, cs=0.1), t["sans_semi"], nsize, t["ink"], cs=0.1)
    if p.get("handle"):
        text(c, ix, ty - 11.5, fit_text(p["handle"], t["mono"], 6.8, iw), t["mono"], 6.8, t["muted"])

    fv = compact(p["followers"])
    fsz = 28.0 if compact_card else 34.0
    if t["display"] == "ArchivoBlack":
        fsz -= 5.0
    fsz = fit_size(fv, t["display"], fsz, iw, 14.0)
    text(c, ix, ty - 46.0, fv, t["display"], fsz, t["ink"])
    label(c, ix, ty - 57.0, "Followers", t["mono"], 6.3, t["muted"], cs=1.0)

    # bottom stats line
    eng_txt = f"{p['engagement']:.1f}%" if p.get("engagement") else "\u2014"
    vtxt = compact(p["avgViews"]) if p.get("avgViews") else "\u2014"
    by2 = y + 30.0
    text(c, ix, by2, eng_txt, t["sans_semi"], 9.2, t["ink"])
    text(c, ix + sw(eng_txt, t["sans_semi"], 9.2) + 4.0, by2, "ER", t["mono"], 6.3, t["muted"])
    text(c, x + w - pad, by2, vtxt + " views" if compact_card else vtxt + " avg views", t["sans_med"], 8.2 if compact_card else 9.0,
         t["ink_soft"], align="right")
    _eng_bar(c, t, ix, y + 13.0, iw, p.get("engagement") or 0.0, h=4.5)


def _eng_bar(c, t, x, y, w, eng, h=4.0):
    c.saveState()
    c.setFillColor(HexColor(mix(t["panel"], t["ink"], 0.10)))
    c.roundRect(x, y, w, h, h / 2.0, stroke=0, fill=1)
    frac = max(0.03, min(1.0, eng / 10.0)) if eng else 0.0
    if frac > 0:
        c.setFillColor(HexColor(t["accent"]))
        c.roundRect(x, y, w * frac, h, h / 2.0, stroke=0, fill=1)
    c.restoreState()


def _bars_block(c, t, x, y_top, w, label_, rows, bar_h=5.2, advance=None):
    """Horizontal labeled bars (ages / locations). Returns the y after block."""
    label(c, x, y_top, label_, t["mono_med"], 7.0, t["muted"], cs=1.3)
    yy = y_top - 27.0
    if not rows:
        text(c, x, yy, "\u2014", t["sans"], 9.0, t["muted"])
        return yy - 14.0
    if advance is None:
        advance = 40.0
    maxv = max(r["pct"] for r in rows) or 1.0
    for r in rows:
        val = f"{r['pct']:.0f}%" if float(r["pct"]).is_integer() else f"{r['pct']:.1f}%"
        text(c, x, yy, fit_text(r["label"], t["sans_med"], 9.0, w - 32.0), t["sans_med"], 9.0, t["ink"])
        text(c, x + w, yy, val, t["mono_med"], 7.8, t["ink_soft"], align="right")
        c.saveState()
        c.setFillColor(HexColor(mix(t["panel"], t["ink"], 0.09)))
        c.roundRect(x, yy - 11.5, w, bar_h, bar_h / 2.0, stroke=0, fill=1)
        c.setFillColor(HexColor(t["accent"]))
        c.roundRect(x, yy - 11.5, max(bar_h, w * min(1.0, r["pct"] / maxv)), bar_h, bar_h / 2.0, stroke=0, fill=1)
        c.restoreState()
        yy -= advance
    return yy


def _gender_block(c, t, x, y_top, w, g):
    label(c, x, y_top, "Gender", t["mono_med"], 7.0, t["muted"], cs=1.3)
    total = g.get("women", 0) + g.get("men", 0) + g.get("other", 0)
    yy = y_top - 27.0
    if total <= 0:
        text(c, x, yy, "\u2014", t["sans"], 9.0, t["muted"])
        return
    parts = [("Women", g.get("women", 0), t["accent"]),
             ("Men", g.get("men", 0), mix(t["panel"], t["ink"], 0.55)),
             ("Other", g.get("other", 0), mix(t["panel"], t["ink"], 0.25))]
    top = max(parts, key=lambda p: p[1])
    text(c, x, yy, f"{top[1]:.0f}%", t["display"], 30.0 if t["display"] != "ArchivoBlack" else 22.0, t["ink"])
    label(c, x, yy - 12.0, top[0], t["mono"], 6.6, t["muted"], cs=1.1)
    # stacked bar
    by = yy - 44.0
    bh = 13.0
    c.saveState()
    c.setFillColor(HexColor(mix(t["panel"], t["ink"], 0.09)))
    c.roundRect(x, by, w, bh, bh / 2.0, stroke=0, fill=1)
    pth = c.beginPath()
    pth.roundRect(x, by, w, bh, bh / 2.0)
    c.clipPath(pth, stroke=0, fill=0)
    cx = x
    for _, val, col in parts:
        if val <= 0:
            continue
        seg = w * (val / total)
        c.setFillColor(HexColor(col))
        c.rect(cx, by, seg, bh, stroke=0, fill=1)
        cx += seg
    c.restoreState()
    # legend
    ly = by - 22.0
    for name_, val, col in parts:
        c.saveState()
        c.setFillColor(HexColor(col))
        c.circle(x + 3.5, ly + 2.8, 3.4, stroke=0, fill=1)
        c.restoreState()
        text(c, x + 13.0, ly, name_, t["sans_med"], 8.8, t["ink"])
        text(c, x + w, ly, f"{val:.0f}%", t["mono_med"], 7.9, t["ink_soft"], align="right")
        ly -= 16.5


def _page_audience(c, t, kit, pro, year):
    _bg(c, t)
    _header(c, t, kit, year)
    _section_title(c, t, "01 \u2014 Platforms & audience", "Platforms & audience")

    platforms = kit.get("platforms") or []
    area_top = 632.0
    card_h = 150.0
    gap = 12.0
    if platforms:
        n = len(platforms)
        if n == 1:
            widths = [CONTENT_W]
        elif n == 2:
            widths = [(CONTENT_W - gap) / 2.0] * 2
        elif n == 3:
            widths = [(CONTENT_W - 2 * gap) / 3.0] * 3
        else:
            widths = [(CONTENT_W - 3 * gap) / 4.0] * 4
        cx = M
        for p, w in zip(platforms, widths):
            _platform_card(c, t, p, cx, area_top - card_h, w, card_h)
            cx += w + gap
    else:
        panel(c, M, area_top - card_h, CONTENT_W, card_h, t["card_radius"], t["panel"], t["panel_line"], 0.8)
        text(c, M + 18.0, area_top - 56.0, "No platforms yet", t["sans_semi"], 11.0, t["ink"])
        text(c, M + 18.0, area_top - 74.0, "Add Instagram, TikTok or YouTube in step 2, and the cards draw themselves here.",
             t["sans"], 8.8, t["ink_soft"])

    # audience panel
    ptop = area_top - card_h - 16.0
    pbot = 122.0
    panel(c, M, pbot, CONTENT_W, ptop - pbot, t["card_radius"], t["panel"], t["panel_line"], 0.8)
    pad = 18.0
    label(c, M + pad, ptop - 24.0, "Audience snapshot", t["mono_med"], 7.2, t["accent"], cs=1.4)
    text(c, PAGE_W - M - pad, ptop - 24.0, "Share of audience, from platform insights", t["mono"], 6.6, t["muted"], align="right")
    rule(c, M + pad, ptop - 33.0, PAGE_W - M - pad, t["panel_line"], 0.7)

    a = kit["audience"]
    ages, gender, locs = a["ages"], a["gender"], a["locations"]
    if not ages and not locs and sum(gender.values()) <= 0:
        text(c, PAGE_W / 2.0, ptop - 96.0, "Audience insights available on request", t["display_italic"], 18.0, t["ink_soft"], align="center")
        text(c, PAGE_W / 2.0, ptop - 118.0, "Add age, gender and location data in step 3 to show the charts here.", t["mono"], 7.0, t["muted"], align="center")
    else:
        top = ptop - 56.0
        bottom_limit = pbot + 26.0
        nrows = max(len(ages), len(locs), 3)
        avail = (top - 27.0) - bottom_limit - 14.0
        advance = 50.0 if nrows <= 1 else max(33.0, min(52.0, avail / (nrows - 1)))
        col1_x, col1_w = M + pad, 168.0
        col2_x, col2_w = col1_x + col1_w + 22.0, 112.0
        col3_x, col3_w = col2_x + col2_w + 22.0, PAGE_W - M - pad - (col2_x + col2_w + 22.0)
        # column dividers
        for dx in (col2_x - 11.0, col3_x - 11.0):
            c.saveState()
            c.setStrokeColor(HexColor(t["panel_line"]))
            c.setLineWidth(0.7)
            c.line(dx, pbot + 18.0, dx, top + 8.0)
            c.restoreState()
        _bars_block(c, t, col1_x, top, col1_w, "Age", ages, advance=advance)
        _gender_block(c, t, col2_x, top, col2_w, gender)
        _bars_block(c, t, col3_x, top, col3_w, "Top locations", locs, advance=advance)

    _footer(c, t, kit, 2, pro)


# ============================================================== PAGE 3 · RATES
def _page_rates(c, t, kit, pro, year):
    _bg(c, t)
    _header(c, t, kit, year)
    _section_title(c, t, "02 \u2014 Rate card & packages", "Rates & packages")

    prof = kit["profile"]
    rates = kit["rates"]
    packages = kit["packages"]
    brands = kit["brands"]
    quote = kit["testimonial"]

    cursor = 624.0
    # column headers
    label(c, M, cursor, "Deliverable", t["mono"], 7.0, t["muted"], cs=1.2)
    label(c, PAGE_W - M, cursor, "Rate (USD)", t["mono"], 7.0, t["muted"], cs=1.2, align="right")
    cursor -= 8.0
    rule(c, M, cursor, PAGE_W - M, t["line"], 0.8)
    cursor -= 3.0

    max_rows = 6 if packages else 8
    shown = rates[:max_rows]
    row_h = 37.0 if len(shown) >= 5 else 43.0
    if shown:
        for r in shown:
            top = cursor
            text(c, M, top - 17.0, fit_text(r["deliverable"], t["sans_semi"], 10.4, 356.0, cs=0.1), t["sans_semi"], 10.4, t["ink"], cs=0.1)
            if r.get("description"):
                text(c, M, top - 29.0, fit_text(r["description"], t["sans"], 7.9, 366.0), t["sans"], 7.9, t["ink_soft"])
            if r["price"] > 0:
                pfont = t["display"] if t["display"] != "ArchivoBlack" else "SpaceGrotesk-Bold"
                psize = 18.5 if t["display"] not in ("ArchivoBlack",) else 14.5
                psize = fit_size(money(r["price"]), pfont, psize, 130.0, 12.0)
                text(c, PAGE_W - M, top - 19.5, money(r["price"]), pfont, psize, t["ink"], align="right")
            else:
                text(c, PAGE_W - M, top - 18.5, "On request", t["display_italic"], 13.0, t["ink_soft"], align="right")
            rule(c, M, top - row_h, PAGE_W - M, t["line"], 0.6)
            cursor -= row_h
        if len(rates) > max_rows:
            cursor -= 13.0
            text(c, PAGE_W - M, cursor, f"+ {len(rates) - max_rows} more formats available on request", t["mono"], 6.6, t["muted"], align="right")
    else:
        panel(c, M, cursor - 58.0, CONTENT_W, 58.0, t["card_radius"], t["panel"], t["panel_line"], 0.8)
        text(c, M + 16.0, cursor - 26.0, "No rates yet", t["sans_semi"], 10.0, t["ink"])
        text(c, M + 16.0, cursor - 42.0, "Add deliverables in step 4, or press \u201cSuggest rates\u201d to fill them from your stats.",
             t["sans"], 8.2, t["ink_soft"])
        cursor -= 58.0

    # ---- packages
    if packages:
        cursor -= 16.0
        label(c, M, cursor, "Packages", t["mono_med"], 7.2, t["accent"], cs=1.4)
        cursor -= 12.0
        ch = 124.0
        n = len(packages)
        gp = 12.0
        w = (CONTENT_W - gp * (n - 1)) / n
        cx = M
        for i, pkg in enumerate(packages):
            featured = n == 3 and i == 1
            fill = t["accent"] if featured else t["panel"]
            stroke = None if featured else t["panel_line"]
            ink = t["on_accent"] if featured else t["ink"]
            soft = t["on_accent"] if featured else t["ink_soft"]
            panel(c, cx, cursor - ch, w, ch, t["card_radius"], fill, stroke, 0.8)
            pad = 12.0
            ix = cx + pad
            iw = w - 2 * pad
            label(c, ix, cursor - 20.0, fit_text(pkg["name"], t["mono_med"], 7.2, iw, cs=1.2), t["mono_med"], 7.2, ink, cs=1.2)
            if pkg["price"] > 0:
                pfont = t["display"] if t["display"] != "ArchivoBlack" else "SpaceGrotesk-Bold"
                psize = fit_size(money(pkg["price"]), pfont, 23.0, iw, 13.0)
                text(c, ix, cursor - 46.0, money(pkg["price"]), pfont, psize, ink)
            else:
                text(c, ix, cursor - 44.0, "On request", t["display_italic"], 12.5, ink)
            yy = cursor - 62.0
            for item in pkg["includes"][:4]:
                c.saveState()
                c.setFillColor(HexColor(soft))
                c.circle(ix + 2.2, yy + 2.6, 1.7, stroke=0, fill=1)
                c.restoreState()
                text(c, ix + 9.0, yy, fit_text(item, t["sans"], 7.6, iw - 9.0), t["sans"], 7.6, soft)
                yy -= 11.0
            if pkg.get("note"):
                nsize = fit_size(pkg["note"], t["display_italic"], 8.0, iw, 6.6)
                text(c, ix, cursor - ch + 10.0, fit_text(pkg["note"], t["display_italic"], nsize, iw), t["display_italic"], nsize, soft)
            cx += w + gp
        cursor -= ch

    # ---- partners
    if brands and cursor > 190.0:
        cursor -= 18.0
        label(c, M, cursor, "Selected partners", t["mono_med"], 7.2, t["accent"], cs=1.4)
        cursor -= 11.0
        cx = M
        p_h = 22.0
        rows_used = 0
        for b in brands:
            btxt = b
            fs = 8.2
            bw = sw(btxt, t["sans_semi"], fs, 0.5) + 19.0
            if bw > CONTENT_W:
                btxt = fit_text(btxt, t["sans_semi"], fs, CONTENT_W - 19.0, cs=0.5)
                bw = CONTENT_W
            if cx + bw > PAGE_W - M and cx > M:
                cx = M
                cursor -= p_h + 7.0
                rows_used += 1
                if rows_used >= 2 or cursor < 160.0:
                    break
            pill(c, cx, cursor - p_h, btxt, t["sans_semi"], fs, t["ink"], fill=None, stroke=t["line"], padx=9.5, h=p_h, cs=0.5)
            cx += bw + 6.0
        cursor -= p_h

    # ---- testimonial
    if quote.get("quote") and cursor > 158.0:
        cursor -= 22.0
        avail_h = cursor - 124.0
        max_lines = 3 if avail_h > 56.0 else 2
        qlines = wrap_text("\u201c" + quote["quote"] + "\u201d", t["display_italic"], 13.6, CONTENT_W - 34.0, max_lines=max_lines)
        qy = cursor - 8.0
        c.saveState()
        c.setFillColor(HexColor(t["accent"]))
        c.rect(M, qy - (len(qlines) - 1) * 17.0 - 3.5, 2.6, (len(qlines) - 1) * 17.0 + 17.5, stroke=0, fill=1)
        c.restoreState()
        for ln in qlines:
            text(c, M + 16.0, qy, ln, t["display_italic"], 13.6, t["ink"])
            qy -= 17.0
        if quote.get("author"):
            sig = quote["author"] + (("  \u2014  " + quote["role"]) if quote.get("role") else "")
            label(c, M + 16.0, qy + 2.0, fit_text(sig, t["mono"], 7.0, CONTENT_W - 34.0, cs=1.0), t["mono"], 7.0, t["muted"], cs=1.0)

    # ---- CTA bar (fixed bottom)
    bar_y, bar_h = 62.0, 52.0
    panel(c, M, bar_y, CONTENT_W, bar_h, t["radius"], t["accent"])
    cta_title = "Let\u2019s work together"
    if t["display_case"] == "upper":
        cta_title = cta_title.upper()
    tfont = t["display"] if t["display"] != "ArchivoBlack" else "SpaceGrotesk-Bold"
    text(c, M + 18.0, bar_y + 18.0, cta_title, tfont, 19.0 if t["display"] != "ArchivoBlack" else 16.0, t["on_accent"])
    bits = [b for b in (prof.get("email"), prof.get("website")) if b]
    if bits:
        cstr = "   \u00b7   ".join(bits)
        cstr = fit_text(cstr, t["mono_med"], 8.2, 262.0, cs=0.4)
        text(c, PAGE_W - M - 18.0, bar_y + 21.5, cstr, t["mono_med"], 8.2, t["on_accent"], cs=0.4, align="right")

    _footer(c, t, kit, 3, pro)


# =============================================================== public API
def _build_document(kit: dict, pro: bool, year: int | None = None):
    register_fonts()
    year = year or datetime.date.today().year
    t = resolve_theme(kit, pro)
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H))
    c.setTitle(f"{(kit['profile'].get('name') or 'Creator')} \u2014 Media Kit {year}")
    c.setAuthor(kit["profile"].get("name") or "Kitwright")
    c.setSubject("Creator media kit & rate card")
    c.setCreator("Kitwright")
    _page_cover(c, t, kit, pro, year)
    c.showPage()
    _page_audience(c, t, kit, pro, year)
    c.showPage()
    _page_rates(c, t, kit, pro, year)
    c.showPage()
    c.save()
    return buf.getvalue(), t


def build_pdf(kit: dict, pro: bool = False) -> bytes:
    data, _ = _build_document(kit, pro)
    return data


def theme_for(kit: dict, pro: bool) -> dict:
    return resolve_theme(kit, pro)


def rasterize(pdf_bytes: bytes, pages=None, dpi=96, fmt="jpeg", quality=82) -> list:
    """Rasterise selected pages of a PDF into image bytes (list of dicts)."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        out = []
        idxs = pages if pages is not None else range(doc.page_count)
        for i in idxs:
            if i < 0 or i >= doc.page_count:
                continue
            page = doc[i]
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            if fmt == "png":
                data = pix.tobytes("png")
            else:
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                b = io.BytesIO()
                img.save(b, format="JPEG", quality=quality, optimize=True)
                data = b.getvalue()
            out.append({"index": i, "bytes": data, "width": pix.width, "height": pix.height})
        return out
    finally:
        doc.close()


def render_preview(kit: dict, pro: bool = False, dpi: int = 92, pages=None) -> dict:
    """Build the PDF and return base64 JPEGs for the requested pages."""
    pdf_bytes, t = _build_document(kit, pro)
    idxs = None
    if pages is not None:
        idxs = sorted({int(p) for p in pages if 0 <= int(p) < TOTAL_PAGES}) or None
    imgs = rasterize(pdf_bytes, pages=idxs, dpi=dpi, fmt="jpeg", quality=80)
    return {
        "pages": [
            {
                "index": it["index"],
                "src": "data:image/jpeg;base64," + base64.b64encode(it["bytes"]).decode("ascii"),
                "width": it["width"],
                "height": it["height"],
            }
            for it in imgs
        ],
        "theme": {"id": t["id"], "name": t["name"]},
        "pro": pro,
        "pdfBytes": len(pdf_bytes),
    }


def render_png(kit: dict, page: int = 0, pro: bool = False, dpi: int = 150) -> bytes:
    pdf_bytes, _ = _build_document(kit, pro)
    imgs = rasterize(pdf_bytes, pages=[page], dpi=dpi, fmt="png")
    if not imgs:
        raise ValueError("page out of range")
    return imgs[0]["bytes"]


def fallback_theme_id():
    return DEFAULT_THEME


# keeps math import referenced for type checkers / linters
_ = math

# Kitwright — Creator Media Kit & Rate Card Generator

> **One-liner:** Type in your numbers, platforms, audience and rates and get an agency-looking,
> print-ready 3-page Media Kit + Rate Card PDF in about three minutes. No sign-up, no account,
> no server-side storage. Start free (watermarked PDF) and unlock Kitwright Pro ($19 once) to
> remove the watermark, use all four studio themes, pick a custom accent colour and export
> 150-dpi PNGs.

- **Stack:** Python 3 + Flask (JSON API + page serving) + ReportLab (vector PDF renderer) +
  PyMuPDF (preview rasterisation) + Pillow (photo masking) + vanilla JS/CSS (no frontend framework).
  No paid APIs, no database, no accounts.
- **Personal data stored:** none. Your kit lives in your browser's `localStorage`; the server
  keeps each request in memory for its duration and discards it.
- **Price:** Free tier · **Kitwright Pro — $19 one-time** (checkout via Gumroad, licence key unlock).
- **Live app:** https://kitwright-app.onrender.com (Render Free) · **Repository:** https://github.com/enstks421913-code/kitwright-app

---

## 1. What it does

### Landing page (`/`)
- Editorial studio look (ivory paper, ink black, terracotta; Instrument Serif × Inter × IBM Plex Mono, self-hosted fonts)
- Hero with a fan of real rendered sample covers, who it is for, problem → 3 steps → "Look inside"
  (3 sample pages) → features → theme gallery (sample PDF per theme) → pricing → privacy → FAQ →
  final CTA → footer, plus a 1200×630 social share card (`static/img/og.jpg`).

### Builder (`/app`)
- **5-step form:** ① Profile (name, handle, niche, tagline, bio, location, email, website, status
  message, photo upload) ② Platforms (up to 4: name / handle / followers / average views /
  engagement — parses `84K`, `22,000`, `5.8%`) ③ Audience (gender, 5 age bands, top 5 locations)
  ④ Rates (up to 8 rows; price 0 = "On request") ⑤ Packages (3, middle highlighted), partner
  brands (up to 12), testimonial.
- **Live preview:** 360 ms debounce, rendered server-side per page (~60–75 ms/page). The preview image
  is rasterised from the *same* PDF engine as the download (WYSIWYG).
- **Suggest rates:** `POST /api/estimate` computes starting prices per format from average views,
  engagement and platform CPM, and shows the arithmetic on every row
  (`22K avg views × $25 CPM × 1.35 engagement factor = $740`).
- **Theme strip:** Editorial (free) / Midnight / Blush / Mint (Pro). Clicking a locked theme opens the
  upgrade modal. Pro also unlocks a custom accent colour (contrast-aware `on_accent`).
- **Photo:** resized in the browser to a 640px JPEG, sent as a data URL, masked in memory
  (circle / arch / rounded / square) — never stored. Without a photo an initials monogram is drawn.
- **Download:** Free = watermarked PDF; Pro = clean PDF + 150-dpi PNG per page.
- **Autosave:** browser `localStorage` only ("Start blank" resets it).
- **Robustness:** long names/bios, 4 platforms, 8 rates, 5 package items, 12 brands — the renderer
  auto-shrinks/truncates/omits blocks to keep 3 pages (a blank kit renders too).
- Responsive (≤1024px: preview on top, form below), keyboard focus rings, `aria-*`,
  `prefers-reduced-motion`.

### Free vs Pro

| | Free | Kitwright Pro |
|---|---|---|
| Builder, live preview, rate estimates | ✅ | ✅ |
| All 3 pages | ✅ | ✅ |
| PDF download | watermarked ("PREVIEW COPY" ribbon + footer line) | **no watermark** |
| Themes | Editorial | **Editorial · Midnight · Blush · Mint** |
| Custom accent colour | — | ✅ |
| PNG export (150 dpi) | — (402 + upgrade modal) | ✅ |
| Price | $0 | **$19 once** (lifetime licence key) |

### File layout

```
.
├── app.py                  Flask app: 2 pages + JSON API + security headers
├── renderer.py             ReportLab 3-page PDF renderer (theme tokens) + PyMuPDF rasterisation
├── themes.py               Design tokens for the four themes
├── kit.py                  Kit validation/normalisation, totals, sample kit
├── estimator.py            Rate estimator (transparent CPM formula)
├── licensing.py            Offline HMAC licence keys, session tokens, Gumroad & LemonSqueezy verification
├── templates/
│   ├── index.html          Landing page
│   └── builder.html        Builder
├── static/
│   ├── css/site.css        All styles (landing, builder, modal)
│   ├── js/core.js          Pure helpers (parsing, totals, slug, normalisation) — unit-tested in quickjs
│   ├── js/ui.js            API wrapper, Pro state, checkout/licence modal, toasts
│   ├── js/landing.js       Landing pricing toggle & Pro state
│   ├── js/app.js           Builder logic
│   ├── fonts/              13 OFL fonts (subset) + OFL licence texts
│   └── img/                Sample/theme covers, og image, favicon
├── samples/                Sample kit JSON, theme sample PDFs, free watermarked PDF, sample portrait
├── marketing/              Gumroad cover (1280×720) and thumbnail (600×600)
├── tools/                  build_fonts.py · make_sample.py · make_license.py
├── tests/                  test_app.py (unittest) · check_js.py (quickjs+lxml) · smoke_live.py
├── evidence/               Render result images and test reports
├── requirements.txt · .env.example · Dockerfile · render.yaml
├── launch_copy.md          Launch copy (Product Hunt / Reddit / X / Show HN / Indie Hackers)
└── README.md
```

---

## 2. Run locally

```bash
pip install -r requirements.txt
python3 app.py                         # http://127.0.0.1:5080/  (builder: /app)
```

To click through the Pro flow without paying (local demo only — exposes a demo licence key):

```bash
RATEKIT_DEV_MODE=1 LICENSE_SECRET=local-demo python3 app.py
# Pricing modal → "use a demo key" → paste → Pro unlocks
```

> Never enable `RATEKIT_DEV_MODE` on a public deployment. Always set `LICENSE_SECRET` in production
> (the built-in fallback secret is public in the source code).

### Tests

```bash
python3 -m unittest discover -s tests -p "test_app.py" -v   # backend: 37 tests
python3 tests/check_js.py                                   # frontend static checks: 205 checks
python3 tests/smoke_live.py                                 # boots the real server, 34 HTTP checks, shuts down
python3 tools/make_sample.py                                # regenerate sample PDFs / landing images
```

---

## 3. Environment variables (see `.env.example`)

| Variable | Purpose |
|---|---|
| `PORT` / `HOST` | Bind address for `python3 app.py` (default `127.0.0.1:5080`) |
| `LICENSE_SECRET` | Signing secret for local licence keys and Pro session tokens. **Required in production.** |
| `RATEKIT_DEV_MODE` | `1` exposes a demo licence key in `/api/config` (local demos only) |
| `CHECKOUT_URL_LIFETIME` | Checkout link for the $19 lifetime unlock — the Gumroad product URL |
| `CHECKOUT_URL_MONTHLY` | Optional monthly link; leave empty to hide the monthly toggle |
| `CHECKOUT_PROVIDER` | Label shown in the modal (e.g. `Gumroad`) |
| `LICENSE_BACKEND` | `auto` (default: local → Gumroad → LemonSqueezy) · `local` · `gumroad` · `lemonsqueezy` |
| `GUMROAD_PRODUCT_ID` | Gumroad product id used to verify licence keys (defaults to the Kitwright Pro product) |
| `LEMONSQUEEZY_LIFETIME_VARIANT_ID` | Only for the optional LemonSqueezy backend |
| `PREVIEW_DPI` | Preview rasterisation resolution (default 86 → 731×946 JPEG) |

---

## 4. Payments — Gumroad ($19 lifetime unlock)

Kitwright Pro is sold as a one-off $19 product on Gumroad:
**Kitwright Pro — Lifetime Media Kit Unlock** → `https://enstks.gumroad.com/l/kitwright-pro`

### How a purchase unlocks Pro
1. The pricing modal's checkout button opens the Gumroad product page (`CHECKOUT_URL_LIFETIME`).
2. Gumroad's receipt email and content page show the buyer a **licence key** (Gumroad "Insert → License key"
   block on the product's content page).
3. The buyer pastes the key into the modal's **"Already have a licence key?"** box.
4. `POST /api/license/activate` calls `licensing.activate(key)`:
   - local `RK-XXXX-XXXX-XXXX-XXXX` keys are verified offline (HMAC-SHA256);
   - otherwise, if `LICENSE_BACKEND` is `gumroad` or `auto`, `activate_gumroad()` calls Gumroad's public
     verification API `POST https://api.gumroad.com/v2/licenses/verify` with `product_id`,
     `license_key` and `increment_uses_count=false` (no API token required). Refunded, charged-back
     or disputed purchases are rejected;
   - the verified purchase is exchanged for a signed Pro session token (lifetime: 10 years). No
     account or buyer record is stored — the token carries only the plan and an opaque key fingerprint.
5. The builder sends the token with render requests; the server removes the watermark, unlocks all
   themes and PNG export.

### Product setup notes (Gumroad)
- Product id: `hcDxcbXDPc4ZriTeHTahaw==` (public; also shown on the product's content page).
- The product has no downloadable file — the deliverable is the licence key itself, with the
  redemption steps in the content page and the receipt email.
- Price: $19 one-time · Category: Business & Money > Marketing & Sales > Social Media ·
  Refund policy: 14-day money-back guarantee.
- Publish requires a connected payout method (Bank Account) on the Gumroad account.

### Operator-minted keys (alternative / support)
```bash
LICENSE_SECRET=... python3 tools/make_license.py --plan lifetime
# RK-XXXX-XXXX-XXXX-XXXX  (1 plan byte + 5 random bytes + 4-byte HMAC tag → base32, 16 chars)
```
Changing `LICENSE_SECRET` invalidates every previously issued token and local key.

### LemonSqueezy (optional legacy path)
`licensing.activate_lemonsqueezy()` still works with `LICENSE_BACKEND=lemonsqueezy`/`auto` and a
`LEMONSQUEEZY_LIFETIME_VARIANT_ID`; it calls LemonSqueezy's public activation API. Nothing needs to be
configured for the Gumroad flow.

---

## 5. Deploy (Render — Free $0)

The repository ships a `render.yaml` blueprint and a `Dockerfile`. For a manual **Render Web Service**:

- **Language / runtime:** Python 3 (runtime sets `PYTHON_VERSION=3.12.7` in `render.yaml`)
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60 app:app`
- **Health check path:** `/api/health`
- **Instance type:** Free ($0/month · 0.1 CPU · 512 MB) — **do not select a paid plan**
- **Region:** Singapore (or the closest free region)
- **Environment variables:**
  - `LICENSE_SECRET` — a long random string (generate with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`)
  - `CHECKOUT_URL_LIFETIME=https://enstks.gumroad.com/l/kitwright-pro`
  - `CHECKOUT_PROVIDER=Gumroad`
  - `LICENSE_BACKEND=auto` (and optionally `GUMROAD_PRODUCT_ID=hcDxcbXDPc4ZriTeHTahaw==`)
  - Do **not** set `RATEKIT_DEV_MODE`

Render's free instances spin down after 15 minutes idle (the first request can take 30–60 s to wake).
The app writes nothing to disk, so the ephemeral filesystem costs nothing in durability.

---

## 6. Privacy & security design

- **No database, no file writes, no accounts, no cookies, no analytics scripts.** `POST /api/render`
  normalises the kit in memory, builds the PDF and discards the request afterwards.
- Photo upload: resized in the browser to a 640px JPEG (≤360 KB data URL), decoded and masked in
  memory with Pillow, embedded in the PDF only. Requests over 700 KB are rejected with 413. Only
  `data:image/(png|jpeg|webp)` is accepted.
- Input validation (`kit.py`): length limits on all strings, control characters stripped, array caps
  (4 platforms, 8 rates, 3 packages, 12 brands, 6 age bands, 5 locations), numeric caps, accent must
  be `#RRGGBB`, theme whitelist (a free user sending a Pro theme falls back to Editorial).
- PDF injection: all text is drawn through ReportLab `drawString` (PDF syntax is escaped). `<script>`
  strings simply print as text (covered by tests).
- HTML/JS: user input reaches the DOM only through `textContent`/`escapeHtml`. CSP:
  `default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self';
  font-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'self'; form-action 'self'`
  plus `X-Content-Type-Options`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`.
- Licensing: HMAC-SHA256 offline keys + expiring tokens; checkout URL only from environment variables.

---

## 7. Renderer summary (studio-grade PDF)

- US Letter 612×792 pt, fixed 3 pages, all vector text (embedded subset fonts) + optional JPEG photo.
- **Page 1 — Cover:** meta rule, large serif name (auto 2-line shrink), italic tagline, theme portrait
  motif (Editorial = arch + terracotta offset print / Midnight = orbit ring + corner brackets /
  Blush = circle + soft halo / Mint = square + thick accent bar), 3-stat band (total reach, weighted
  engagement, average views), About, platform chips, contact card with "Currently" block.
- **Page 2 — Platforms & Audience:** platform cards (1 hero, 2–4 equal grid, engagement bar 0–10%),
  audience panel (age/gender stacked bars + legend, top locations bars), graceful empty states.
- **Page 3 — Rates & Packages:** rate table (max 6 rows + "N more formats on request", 0 = "On
  request"), 3 package cards (middle highlighted), partner brand chips (max 2 rows), testimonial,
  fixed CTA bar. Blocks are omitted automatically when space runs out.
- **Free watermark:** diagonal "PREVIEW COPY" ribbon (cover) + footer line on every page:
  "PREVIEW · Made with Kitwright — remove this watermark with Pro".
- **Typography:** Instrument Serif (+Italic), DM Serif Display (+Italic), Archivo Black, Space Grotesk
  (Medium/Bold), Inter (4 weights), IBM Plex Mono (2 weights) — all OFL, reproducible via
  `tools/build_fonts.py`.

---

## 8. Rate estimator formula (`estimator.py`)

```
expected_views    = avg_views (or followers × platform view rate: IG 30% · TikTok 45% · YT 15% · LinkedIn 25% …)
engagement_factor = clamp(engagement / 3.0, 0.75, 1.35)      # 3% = neutral
rate              = round10(expected_views × CPM ÷ 1000 × engagement_factor)
floor             = per-format minimum (e.g. Reels $100)
UGC               = round10(clamp(0.0045 × largest follower count + 80, 150, 1500))
```

- Starting CPMs: IG Reel/Carousel $25, IG Story $15, TikTok $20, YouTube Dedicated $22 · Integration
  $28 (views × 0.6) · Short $15, LinkedIn $30, X $12, Pinterest $12, Twitch $10, Newsletter $35,
  Podcast $25, Blog $20.
- The largest platform gets every format; others get one representative format + UGC, max 8 rows.
  Every number is editable and the arithmetic is shown in the UI and API response.
- These are conservative starting points based on publicly cited sponsored-content CPM ranges, not
  market data (labelled "estimate" everywhere).

---

## 9. Verification results

| Check | Command | Result |
|---|---|---|
| Backend unit/integration | `python3 -m unittest discover -s tests -p "test_app.py"` | **37/37 pass** — pages/CSP headers, 3 render formats, watermark on/off, theme locking/fallback, licence issue/verify/expiry/tamper, Gumroad verification (success, refunded/chargeback/disputed rejection, network failure), input caps, hostile input, 413/404/405/402, estimator |
| Frontend static checks | `python3 tests/check_js.py` | **205/205 pass** — quickjs syntax check, core.js unit tests, HTML duplicate ids, JS-referenced ids, local assets, CSP inline-script/handler ban, CSS assets |
| Live server smoke | `python3 tests/smoke_live.py` | **34/34 pass** — real `app.py` boot, HTTP checks, 8 concurrent requests all 200, port closed after shutdown (`evidence/live_smoke.json`) |
| Render performance (local) | smoke timings | preview 1 page ~60 ms / 3 pages ~65 ms, PDF ~40 ms, 8 concurrent ~150 ms |
| PDF visual review | `evidence/sample/*.jpg`, `evidence/edge/*.jpg` | 4 themes × 3 pages, free watermark, blank/max/minimal kit, custom accent, locked-theme fallback |
| Live browser check (Playwright, Chromium) | `evidence_live/run_live_browser_check.py` → `evidence_live/live_checks.json`, `evidence_live/*.png` | **27/27 pass** against https://kitwright-app.onrender.com — desktop 1280×800 and mobile 390×844: landing, pricing (only $19 lifetime), upgrade modal → Gumroad URL, builder live preview, free PDF download, no horizontal overflow, no console errors |

---

## 10. Limitations & next steps

- **No monthly plan on sale**: the Gumroad product is the $19 lifetime unlock. The monthly toggle hides
  itself while `CHECKOUT_URL_MONTHLY` is empty.
- The 14-day refund promise in the landing FAQ and the Gumroad listing is an operator commitment —
  keep it (or change the policy text) before selling.
- No social-account sync (manual entry only), English PDF only, no shareable live page — roadmap items.
- Sample persona "Maya Chen", testimonials, partner brands and the sample portrait are fictional demo
  data (portrait is an AI-generated image).

---

## 11. Launch

`launch_copy.md` holds English launch copy: Product Hunt (tagline, description, maker comment, gallery
captions, checklist), 5 Reddit subreddit posts, an X launch post/thread, Show HN, Indie Hackers and
creator outreach DMs/emails.

Suggested order: ① domain · deploy · payment link (done via Render + Gumroad) → ② give 10 creators
free keys for beta → ③ iterate → ④ launch on Product Hunt + Reddit together.

# Kitwright — Launch Copy (English)

Everything below is written for the US / global creator audience. Swap `[link]` for your URL before posting. No metrics, testimonials or user counts are invented here — only claim what the product actually does.

---

## 0. Positioning cheatsheet

| | |
|---|---|
| **Name** | Kitwright |
| **One-liner** | A media kit & rate card generator for creators, freelancers and small businesses — a print-ready 3-page PDF in about three minutes, no sign-up. |
| **Tagline (≤60 chars)** | Media kits and rate cards that look agency-made (47) |
| **Alt tagline** | Your media kit + rate card, done in 3 minutes (45) |
| **Short description (≤260)** | Type in your numbers, audience and rates. Kitwright lays them out as a 3-page US-Letter media kit — cover, audience charts and a rate card with packages — and exports a PDF that looks like an agency designed it. Free to build; $19 once to remove the watermark. (255) |
| **Audience** | Micro-creators (1K–250K), UGC creators, YouTubers, podcasters, newsletter writers, freelance designers & coaches who pitch brands or clients |
| **Core promise** | Look like you've done this before — before the first call |
| **Price** | Free (watermarked PDF, Editorial theme) · Pro $19 lifetime (no watermark, 4 themes, custom accent, PNG exports) |
| **Differentiators** | 3 full pages (not a one-pager) · transparent rate estimator · 4 art-directed themes · no account, nothing stored on servers · pay once instead of a subscription |
| **Tone** | Calm, editorial, confident. Short sentences. No hype emojis, no "revolutionary". |

**Objection quick-answers**
- *"Canva has free templates."* — True. They also have a blank page and 40 decisions. Kitwright is the layout, the charts and the rate math done for you.
- *"I have 4K followers."* — Perfect. The kit scales to your numbers; brands work with small, engaged creators every day.
- *"Is my data private?"* — Your kit lives in your browser and renders in memory. No account, no database, no tracking pixels.
- *"Why pay if there are free tools?"* — Free tools give you a watermarked page. $19 once removes the watermark, unlocks all four themes and PNG exports — and it isn't a subscription.

---

## 1. Product Hunt

**Name:** Kitwright
**Tagline:** Media kits and rate cards that look agency-made
**Description (260 max):**
> Type in your numbers, audience and rates. Kitwright lays them out as a 3-page US-Letter media kit — cover, audience charts and a rate card with packages — and exports a PDF that looks like an agency designed it. Free to build; $19 once to remove the watermark.

**Topics:** Creator Economy, Design Tools, Productivity, SaaS, No-Code

**Gallery captions (5 slides)**
1. "Win the deal before the first call." — Landing hero with the sample kit.
2. "Type on the left, watch your kit compose itself on the right." — Builder with live preview.
3. "Four themes, one kit: Editorial, Midnight, Blush, Mint." — Theme covers.
4. "Rates that price themselves." — Rate card page with the estimator note.
5. "Free to build. $19 once to make it yours." — Pricing + watermark comparison.

**Maker's first comment (post immediately after launch):**

> Hey Product Hunt 👋
>
> I kept seeing the same thing in creator Discords: someone gets their first brand-deal email, panics, and sends back a screenshot of their follower count — or a Canva template they gave up on after two hours.
>
> A media kit is really just three pages: who you are, who you reach, and what you charge. So I built Kitwright to make those three pages look like a designer made them:
>
> • **A real 3-page PDF** (US Letter): cover with your photo and headline stats, audience charts, and a rate card with packages.
> • **A rate estimator that shows its math** — avg views × a public CPM range × an engagement factor, fully editable. It's a starting point, not gospel.
> • **Four art-directed themes** — Editorial is free; Midnight, Blush and Mint come with Pro.
> • **No account, nothing stored.** Your kit is saved in your browser and rendered in memory. There's no database to leak.
>
> Pricing is deliberately simple: free to build and download a watermarked PDF — $19 once to remove the watermark, unlock every theme, custom accent colours and 150-dpi PNGs. One good deal pays for it many times over.
>
> I'd love your honest feedback: what would make this a no-brainer for a creator you know? And if you're a creator, tell me what's missing from the kit — I'll build the most-requested thing next.
>
> Thanks for having a look 🙏

**Launch-day checklist**
- [ ] 12:01 AM PT (Product Hunt resets at midnight PT) — publish, then post the maker comment within 2 minutes.
- [ ] Reply to every comment within 10 minutes during the first 3 hours.
- [ ] First gallery image is the landing hero (clear value in 1 second).
- [ ] Ask 5–10 friends/creators to *use* the tool and leave a real comment — never ask for upvotes.
- [ ] Post the X thread + LinkedIn at 8 AM PT; Reddit posts spread across the afternoon (see below).
- [ ] Pin a comment with a link to the free sample PDF (lets people judge the output before signing up for anything — there's nothing to sign up for anyway).

---

## 2. Reddit

**House rules first:** every subreddit below removes link-only posts. Lead with the problem and what you learned; put the link at the bottom and disclose that you made it. Check each sub's self-promo rules on the day — some only allow tools in weekly threads (r/NewTubers Tool Tuesday, r/podcasting weekly promo thread, etc.).

### 2.1 r/SideProject — maker angle

**Title:** I built a 3-page media kit + rate card generator for creators — no sign-up, nothing stored on the server

**Body:**

> A friend of mine is a 12K-follower TikTok creator. She got her first brand email last month and asked me to "look at her media kit". She didn't have one. She sent a screenshot of her analytics and wrote "my rate is like $400 I think?"
>
> So I built Kitwright: you type in your platforms, audience and rates on the left, and it draws a 3-page PDF on the right — cover, audience charts, rate card with three packages. The preview is rendered from the same PDF engine as the download, so what you see is exactly what you send.
>
> A few design decisions I'm happy with:
> - **No account, no database.** Your kit is stored in localStorage and rendered in memory per request. Honestly, it started as a "privacy-first" gimmick and ended up being the easiest architecture I've ever shipped.
> - **An estimator that shows its arithmetic.** It suggests fees from avg views × a platform CPM × engagement factor (e.g. 22K views × $25 CPM × 1.35 = $740) and labels everything as a starting point.
> - **Free tier is a real kit**, just with a "Preview copy" ribbon on the PDF. Pro is $19 once to remove it and unlock three more themes + PNG exports. I chose a one-time price because I hate subscriptions too.
>
> Stack: Python + Flask, ReportLab for the vector PDF, PyMuPDF to rasterise previews, vanilla JS. Fonts are OFL and self-hosted.
>
> Things I'm unsure about: whether $19 is too cheap, whether creators actually want PNG exports, and whether the free watermark is the right incentive. Would love a tear-down.
>
> Link: [link] (there's a sample PDF on the landing page if you don't feel like typing).

### 2.2 r/NewTubers — value-first

**Title:** What a brand manager actually looks for in a media kit (and a free way to make one in 3 minutes)

**Body:**

> I've spent a lot of time looking at media kits and talking to creators about their first sponsorships. If you're about to pitch your first brand, here's the whole checklist a brand manager runs through in the first 10 seconds:
>
> 1. **Who are you?** Name, handle, niche — one line, not a paragraph.
> 2. **How big is the reach?** Total followers and an *average views per post* number. Beginners underestimate how much brands care about views vs. followers.
> 3. **How engaged are they?** Engagement rate (likes+comments ÷ followers, as a %). 3%+ is healthy on most platforms.
> 4. **Who is the audience?** Age range, gender split, top 3 countries. Screenshots from YouTube Studio are fine, charts are better.
> 5. **What does it cost, and for what?** A short rate card with 3 packages (Starter / Storyteller / Partner). Always show three — people don't pick the cheapest or the most expensive.
>
> I got tired of seeing creators send screenshots, so I built a free tool that turns those numbers into a 3-page PDF: **Kitwright** — [link]. No sign-up; the free download has a small preview watermark, and there's a $19 lifetime option if you want it clean.
>
> Even if you don't use it, steal the 5-point checklist above. That's the whole game.

### 2.3 r/InstagramMarketing — problem/insight angle

**Title:** "What are your rates?" — how to answer so the deal doesn't stall

**Body:**

> The fastest way to lose momentum with a brand is to reply to "can you send your media kit and rates?" with something vague. Brand managers are comparing several creators at once; the one who sends a clear 3-page PDF with packages gets the next call.
>
> What I've seen work:
> - **Put prices in writing.** "Reel $740, Story set $160, Carousel $450" beats "depends on scope". You can always negotiate later.
> - **Sell packages, not line items.** A Starter (single post), a Storyteller (multi-format) and a Partner (30-day retainer) give them a middle option to pick.
> - **Show engagement rate and audience split.** "78% women, 46% aged 25–34, 68% US" reassures a brand more than a follower count.
> - **Make it look like you've done this before.** A clean one-page layout is a signal of reliability.
>
> I built a small tool that lays this out as a 3-page media kit and rate card in about three minutes, with a rate estimator that shows its formula: [link]. Free to build, no account needed. Mods, happy to remove the link if this isn't allowed — the checklist above stands on its own.

### 2.4 r/UGCcreators — rate card angle

**Title:** UGC vs. posted content — how I quote both on a rate card (free generator in comments)

**Body:**

> One mistake newer UGC creators make: quoting the same price for UGC (brand-owned content, no posting to your channel) and a sponsored post. They're different products:
>
> - **Sponsored post / Reel:** you're renting your audience. Price from reach: avg views × a CPM range, adjusted for engagement.
> - **UGC (no posting):** you're selling production — script, shoot, edit, revisions. A flat fee. Typically anchored to your audience size but much less sensitive to engagement.
>
> My rule of thumb for a baseline: expected views × $15–25 per 1,000 views for short-form video, × 0.75–1.35 depending on whether engagement is weak or strong (3% = neutral). For UGC, a flat fee starting around $150 and rising with your portfolio, capped around $1,500 unless demand says otherwise. These are *starting points*, not market data — your past invoices beat any formula.
>
> I put that exact formula into a small tool I built: type in your platforms, press "Suggest rates", and it fills a rate card with each line's math shown, so you can edit from a sane baseline. You get a 3-page PDF media kit too: [link]. Free to build; the clean (no-watermark) version is $19 once. Tell me what's wrong with the formula and I'll adjust it.

### 2.5 Short variants

- **r/Entrepreneur:** "I built a $19 tool for creators — the whole product is one PDF. Here's the unit economics question I'm chewing on…" (focus on the pricing/positioning discussion; link in comment.)
- **r/podcasting:** "For podcasters: a 3-page media kit with a 'Podcast mid-roll read' line in the rate card — anyone else quoting per 1,000 downloads? Here's the formula I use…"
- **r/Newsletter:** "Media kits for newsletters: 42% open rate × subscriber count × $35 CPM… here's the template I made."

---

## 3. X / Twitter

**Launch post (single):**

> Brands ask for your media kit. Most creators send a screenshot and a hope.
>
> Kitwright turns your numbers, audience and rates into a 3-page PDF that looks agency-made — in about 3 minutes.
>
> Free to build. $19 once to remove the watermark.
> [link]

**Thread (7 posts):**

1. I built a small tool for creators who are tired of making media kits in Canva at 1am: Kitwright. Type your numbers on the left → get a 3-page PDF on the right. → [link]
2. Page 1 is the cover: name, niche, headline stats (total reach, avg engagement, avg views), bio, contact. Your photo goes in a theme-shaped frame — or your initials in an arch if you'd rather not.
3. Page 2 is the audience: platform cards with engagement bars, age + gender + top-location charts drawn as clean vector bars — not screenshots of Instagram Insights.
4. Page 3 is the rate card: price per format, three packages with the middle one highlighted, past partners, a testimonial and a "let's work together" bar with your email.
5. Press "Suggest rates" and it fills a starting price per format and shows its math: 22K avg views × $25 CPM × 1.35 engagement factor = $740. Starting points, not gospel — every number is editable.
6. Four themes: Editorial (free), Midnight, Blush, Mint. No account. Nothing stored on the server — your draft lives in your browser and is rendered in memory.
7. Free to build and download with a small preview watermark. Pro is $19 once: no watermark, all four themes, custom accent colour, 150-dpi PNGs. → [link]

**Reply to your own post (pinned):**
> Sample kit (fiction creator Maya Chen) — judge the output before typing anything: [sample PDF link]

**Creator DM (short, personal — don't spam):**
> Hey [Name] — loved your [specific series/video]. Random question: do you have a media kit you send brands, or is it a rate-in-the-DM situation? I built a little generator that makes a 3-page one in a few minutes — want a free lifetime key? No strings, curious if it's useful to you.

---

## 4. LinkedIn

> A brand manager looks at a creator's media kit for about ten seconds.
>
> In those ten seconds they want: who you are, how many people you reach on average (not just followers), how engaged they are, who they are, and what you charge for what.
>
> I built Kitwright to package exactly that into three pages:
> 01 Cover — identity + headline numbers
> 02 Audience — platform cards + age/gender/location charts
> 03 Rates — a rate card, three packages and a contact bar
>
> It's built for creators, freelancers and small businesses who need to look credible before the first call — without learning InDesign or fighting a Canva template.
> Free to build, no sign-up; $19 once for watermark-free PDFs, all four themes and PNG exports.
> → [link]

---

## 5. Show HN

**Title:** Show HN: Kitwright – Media kit and rate card generator for creators (3-page PDF, no sign-up)
**Text:**

> Hi HN — I built a small web tool that turns a creator's numbers (platforms, followers, avg views, engagement, audience split, rates) into a print-ready 3-page media kit: cover, audience charts, and a rate card with packages.
>
> A few implementation notes:
> - The PDF is drawn server-side with ReportLab using theme tokens (paper, ink, accent, type family, corner radius). No HTML-to-PDF browser dependency.
> - The live preview is rasterised from the *same* PDF with PyMuPDF, so the preview is literally the download.
> - A deterministic rate estimator (avg views × CPM table × engagement factor, floor per format) fills starting prices and shows its arithmetic.
> - No database, no accounts. The kit stays in localStorage and is rendered in memory per request. Licence keys are verified through Gumroad's public licence API (no API token, no storage) and exchanged for a short-lived signed Pro token.
> - Free PDFs have a watermark; Pro ($19 once) removes it and unlocks 3 more themes + PNG export. Checkout is Gumroad; one licence key unlocks the kit in the browser.
>
> I'd appreciate feedback on the PDF layout engine, the pricing, and the wording of the rate estimator — I'm wary of presenting estimates as facts, so every number is labelled and editable.
>
> [link]

---

## 6. Indie Hackers (milestone / discussion post)

**Title:** Launched Kitwright: a $19 lifetime tool that turns creator stats into an agency-looking media kit

**Body:**

> Shipped last week: Kitwright — type your platforms, audience and rates, get a 3-page media kit PDF (cover, audience charts, rate card) in a few minutes.
>
> Why this niche: creators need a media kit every time a brand asks, and the alternatives are a blank Canva template or a $29/month AI tool that connects to your social accounts. I went the opposite way: no account, no API keys, no subscription — a pay-once Pro tier at $19 that removes the watermark, unlocks four themes and PNG exports.
>
> What I'm measuring: free → pricing-modal opens, free PDF downloads, licence activations. What I'm trying to figure out: is $19 the right anchor, or does a "pay what you want, minimum $9" ladder convert better for impulse creator tools? Would love your take.

---

## 7. Creator outreach email

**Subject:** Noticed you don't have a media kit — want a free key?
(or: "Quick media-kit template for [Name], on the house")

> Hi [Name],
>
> I've been following your [specific series] for a while — the [specific detail] one was great.
>
> I built a small tool called Kitwright that turns your numbers into a 3-page media kit & rate card PDF (cover, audience charts, rates + packages) in about three minutes. I'm looking for honest feedback from creators, and I'd like to give you a lifetime Pro key — no payment, no strings.
>
> If you're up for it, reply "yes" and I'll send the link and key. If not, no worries at all — here's a sample kit anyway in case it's useful: [link]
>
> [Your name]

---

## 8. Short-form hooks (10)

1. "Your media kit is the first impression — stop sending screenshots."
2. "This 3-page PDF took 3 minutes. Brands think it took a designer."
3. "What a brand manager actually checks in the first 10 seconds of your media kit."
4. "The formula I use to price a Reel: 22K views × $25 CPM × 1.35 = $740. Here's the rest."
5. "POV: a brand asks for your rates and you just send this."
6. "3 things every creator rate card needs (and 2 nobody reads)."
7. "Free tool: type your numbers → get an agency-looking media kit."
8. "UGC vs sponsored post — they are NOT the same price. Here's how to quote both."
9. "No account. No database. Your media kit lives in your browser — here's why that matters."
10. "I built the layout, the charts and the math so you can just fill in the blanks."

---

## 9. Assets & UTM notes

- UTM scheme: `?utm_source=producthunt|reddit|x|linkedin|email&utm_campaign=launch`
- Landing `og.jpg` is 1200×630 and wired via `og:image` (update the domain to an absolute URL after deployment).
- Sample PDF for comments: `/samples/sample-media-kit-editorial.pdf` (clearly labelled as a fictional sample persona, Maya Chen).
- Keep the 14-day refund line in the FAQ accurate — honour it, or edit `templates/index.html` before selling.

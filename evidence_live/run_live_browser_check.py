#!/usr/bin/env python3
"""Live browser verification for the deployed Kitwright app (Playwright + Chromium).

Checks the live URL at desktop 1280x800 and mobile 390x844, saves screenshots and
a JSON report (`live_checks.json`) into this folder.

Run (needs the `playwright` package and a Chromium build):
    python3 evidence_live/run_live_browser_check.py
"""
import json
import os
import time

from playwright.sync_api import sync_playwright

BASE = os.environ.get("KITWRIGHT_URL", "https://kitwright-app.onrender.com")
OUT = os.path.dirname(os.path.abspath(__file__))
MOBILE_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36")

res = {"base": BASE, "checks": []}


def chk(name, ok, detail=""):
    res["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + (" :: " + str(detail)[:160] if detail else ""))


def preview_ready(pg):
    return pg.evaluate(
        "(function(){var i=document.getElementById('preview-img');"
        "return i && i.complete && i.naturalWidth>600 && /^data:image/.test(i.src);})()"
    )


with sync_playwright() as p:
    b = p.chromium.launch(headless=True)

    # ------------------------------------------------ Desktop 1280x800
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1, accept_downloads=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

    t = time.time()
    r = pg.goto(BASE + "/", wait_until="networkidle", timeout=120000)
    chk("desktop 1280: landing 200", r.status == 200, f"{r.status} in {time.time() - t:.1f}s")
    chk("desktop 1280: title", "Kitwright" in pg.title(), pg.title())
    chk("desktop 1280: h1 visible", pg.locator("h1").is_visible(), pg.inner_text("h1").replace("\n", " ")[:70])
    pg.screenshot(path=f"{OUT}/desktop_1280_landing.png")
    pg.screenshot(path=f"{OUT}/desktop_1280_landing_full.png", full_page=True)
    ov = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    chk("desktop 1280: no horizontal overflow", ov <= 1, f"overflow {ov}px")

    pg.locator("#pricing").scroll_into_view_if_needed()
    pg.wait_for_timeout(400)
    chk("desktop 1280: price shows $19 one time",
        pg.inner_text("#price-amount") == "$19" and pg.inner_text("#price-unit") == "one time",
        pg.inner_text("#price-amount") + " " + pg.inner_text("#price-unit"))
    vis = [pg.locator(".pricing__toggle button").nth(i).is_visible()
           for i in range(pg.locator(".pricing__toggle button").count())]
    chk("desktop 1280: monthly toggle hidden (no monthly checkout)", vis == [True, False], vis)
    pg.screenshot(path=f"{OUT}/desktop_1280_pricing.png")

    pg.click("#pro-cta")
    pg.wait_for_selector("#kw-modal:not([hidden])", timeout=10000)
    pg.wait_for_timeout(900)
    chk("desktop 1280: upgrade modal opens", pg.locator("#kw-modal").is_visible())
    chk("desktop 1280: modal hides monthly plan, shows lifetime",
        pg.locator('.plan-opt[data-plan="monthly"]').is_hidden() and pg.locator('.plan-opt[data-plan="lifetime"]').is_visible())
    pg.screenshot(path=f"{OUT}/desktop_1280_upgrade_modal.png")
    try:
        with pg.expect_popup(timeout=15000) as pi:
            pg.click("#kw-checkout-btn")
        pop = pi.value
        try:
            pop.wait_for_load_state("domcontentloaded", timeout=20000)
        except Exception:
            pass
        url = pop.url
        chk("desktop 1280: checkout opens Gumroad product URL", "enstks.gumroad.com/l/kitwright-pro" in url, url[:160])
        pop.close()
    except Exception as e:  # noqa: BLE001
        chk("desktop 1280: checkout opens Gumroad product URL", False, repr(e)[:200])
    pg.wait_for_timeout(300)

    r = pg.goto(BASE + "/app", wait_until="networkidle", timeout=120000)
    chk("desktop 1280: builder 200", r.status == 200, r.status)
    pg.wait_for_timeout(2800)
    chk("desktop 1280: live preview rendered from sample kit", preview_ready(pg),
        pg.evaluate("document.getElementById('preview-img').naturalWidth"))
    pg.screenshot(path=f"{OUT}/desktop_1280_builder.png")
    ov = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    chk("desktop 1280: builder no horizontal overflow", ov <= 1, f"overflow {ov}px")
    top = pg.evaluate("""(function(){var e=document.getElementById('btn-png');var r=e.getBoundingClientRect();
        var t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return t?t.tagName+'#'+t.id:null;})()""")
    chk("desktop 1280: preview PNG button is not covered", top == "BUTTON#btn-png", top)
    try:
        with pg.expect_download(timeout=30000) as di:
            pg.click("#btn-download-2")
        dl = di.value
        dl.save_as(f"{OUT}/desktop_download_free.pdf")
        chk("desktop 1280: PDF download (preview action) triggered", True, dl.suggested_filename)
    except Exception as e:  # noqa: BLE001
        chk("desktop 1280: PDF download (preview action) triggered", False, repr(e)[:200])
    try:
        pg.click("#btn-png")
        pg.wait_for_timeout(1000)
        chk("desktop 1280: PNG click on free opens upgrade modal", pg.locator("#kw-modal").is_visible())
        pg.keyboard.press("Escape")
    except Exception as e:  # noqa: BLE001
        chk("desktop 1280: PNG click on free opens upgrade modal", False, repr(e)[:200])
    chk("desktop 1280: no page/console errors", len(errs) == 0, "; ".join(errs)[:300])
    ctx.close()

    # ------------------------------------------------ Mobile 390x844
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                        has_touch=True, accept_downloads=True, user_agent=MOBILE_UA)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    t = time.time()
    r = pg.goto(BASE + "/", wait_until="networkidle", timeout=120000)
    chk("mobile 390: landing 200", r.status == 200, f"{r.status} in {time.time() - t:.1f}s")
    chk("mobile 390: layout viewport is 390", pg.evaluate("innerWidth") == 390, pg.evaluate("innerWidth"))
    pg.screenshot(path=f"{OUT}/mobile_390_landing.png")
    pg.screenshot(path=f"{OUT}/mobile_390_landing_full.png", full_page=True)
    ov = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    chk("mobile 390: no horizontal overflow", ov <= 1, f"overflow {ov}px")
    chk("mobile 390: h1 visible", pg.locator("h1").is_visible())

    pg.locator("#pricing").scroll_into_view_if_needed()
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/mobile_390_pricing.png")
    pg.click("#pro-cta")
    pg.wait_for_selector("#kw-modal:not([hidden])", timeout=10000)
    pg.wait_for_timeout(800)
    chk("mobile 390: upgrade modal opens", pg.locator("#kw-modal").is_visible())
    pg.screenshot(path=f"{OUT}/mobile_390_upgrade_modal.png")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(300)

    r = pg.goto(BASE + "/app", wait_until="networkidle", timeout=120000)
    chk("mobile 390: builder 200", r.status == 200, r.status)
    pg.wait_for_timeout(3000)
    chk("mobile 390: layout viewport is 390", pg.evaluate("innerWidth") == 390, pg.evaluate("innerWidth"))
    ov = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    chk("mobile 390: builder no horizontal overflow", ov <= 1, f"overflow {ov}px")
    chk("mobile 390: live preview rendered from sample kit", preview_ready(pg))
    pg.screenshot(path=f"{OUT}/mobile_390_builder.png")
    pg.screenshot(path=f"{OUT}/mobile_390_builder_full.png", full_page=True)
    try:
        with pg.expect_download(timeout=30000) as di:
            pg.click("#btn-download-2")
        dl = di.value
        dl.save_as(f"{OUT}/mobile_download_free.pdf")
        chk("mobile 390: PDF download triggered", True, dl.suggested_filename)
    except Exception as e:  # noqa: BLE001
        chk("mobile 390: PDF download triggered", False, repr(e)[:200])
    chk("mobile 390: no page errors", len(errs) == 0, "; ".join(errs)[:300])
    ctx.close()
    b.close()

res["passed"] = sum(1 for c in res["checks"] if c["ok"])
res["total"] = len(res["checks"])
res["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
json.dump(res, open(f"{OUT}/live_checks.json", "w"), ensure_ascii=False, indent=2)
print(f"\n{res['passed']}/{res['total']} live browser checks passed")

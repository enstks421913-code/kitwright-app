#!/usr/bin/env python3
"""Front-end checks without a browser.

1. Parses every static/js/*.js with quickjs (syntax check).
2. Loads core.js into quickjs and asserts its pure helpers.
3. Parses templates/*.html with lxml: duplicate ids, element ids referenced by
   the page's JS, local asset paths, and basic accessibility wiring.

Run:  python3 tests/check_js.py
Exit code 0 = all checks passed.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS_DIR = os.path.join(ROOT, "static", "js")
TPL_DIR = os.path.join(ROOT, "templates")

import quickjs  # noqa: E402
from lxml import html as lxml_html  # noqa: E402

failures = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        failures.append(msg)
        print("  FAIL:", msg)


def test_js_syntax():
    print("• JS syntax (quickjs)")
    for fn in sorted(os.listdir(JS_DIR)):
        if not fn.endswith(".js"):
            continue
        src = open(os.path.join(JS_DIR, fn), encoding="utf-8").read()
        ctx = quickjs.Context()
        ctx.set_memory_limit(128 * 1024 * 1024)
        ctx.set_max_stack_size(4 * 1024 * 1024)
        try:
            ctx.eval("var __s = " + json.dumps(src) + "; new Function(__s); 1")
            check(True, f"{fn} parses")
        except Exception as e:  # pragma: no cover - failure path
            check(False, f"{fn} failed to parse: {e}")


def test_core_logic():
    print("• core.js pure helpers (quickjs)")
    ctx = quickjs.Context()
    src = open(os.path.join(JS_DIR, "core.js"), encoding="utf-8").read()
    ctx.eval(src + "\nvar __C = globalThis.KWCore; 1;")

    def ev(expr):
        return ctx.eval("JSON.stringify(" + expr + ")")

    def val(expr):
        return json.loads(ev(expr))

    # parseNumber
    for inp, want in [('"84K"', 84000), ('"1.2M"', 1200000), ('"$1,800"', 1800), ('"5.8%"', 5.8),
                      ('"abc"', 0), ('""', 0), ("42", 42), ('"84,500"', 84500), ('"2.5k"', 2500)]:
        check(val(f"__C.parseNumber({inp})") == want, f"parseNumber({inp}) == {want}")

    # compact
    for inp, want in [(84000, "84K"), (138400, "138.4K"), (127900, "127.9K"), (1200000, "1.2M"), (950, "950"), (0, "0")]:
        got = val(f"__C.compact({inp})")
        check(got == want, f"compact({inp}) == {want} (got {got})")

    check(val("__C.fmtMoney(1800)") == "$1,800", "fmtMoney(1800)")
    check(val("__C.fmtMoney(0)") == "$0", "fmtMoney(0)")

    # kitTotals mirrors server
    sample_path = os.path.join(ROOT, "samples", "sample-kit.json")
    sample = json.load(open(sample_path, encoding="utf-8"))
    ctx.eval("var __S = " + json.dumps(sample) + "; 1;")
    totals = val("__C.kitTotals(__S)")
    check(totals["totalReach"] == 84_000 + 31_500 + 12_400, "kitTotals totalReach = 127900")
    check(totals["engagement"] == 6.3, f"kitTotals engagement = 6.3 (got {totals['engagement']})")
    check(totals["avgViews"] == round((22000 + 41000 + 9100) / 3), f"kitTotals avgViews (got {totals['avgViews']})")

    # normalizeKit is defensive
    check(val("__C.normalizeKit(null).theme") == "editorial", "normalizeKit(null).theme")
    check(val("__C.normalizeKit('junk').platforms.length") == 1, "normalizeKit('junk') platforms")
    check(val("__C.normalizeKit({theme:'neon', accent:'red'}).theme") == "editorial", "invalid theme falls back")
    check(val("__C.normalizeKit({theme:'neon', accent:'red'}).accent") == "", "invalid accent dropped")
    check(val("__C.normalizeKit({accent:'#ff7a59'}).accent") == "#FF7A59", "valid accent upper-cased")
    check(val("__C.normalizeKit({platforms: new Array(9).fill({name:'X', followers: 1})}).platforms.length") == 4, "platforms capped at 4")
    check(val("__C.normalizeKit({rates: new Array(20).fill({deliverable:'A', price: 1})}).rates.length") == 8, "rates capped at 8")
    check(val("__C.normalizeKit({packages: []}).packages.length") == 3, "packages padded to 3")
    check(val("__C.normalizeKit({brands: 'A, B , , C'}).brands.length") == 3, "brands string parsed")
    check(val("__C.normalizeKit({audience:{ages:[{label:'18-24', pct:'50'}]}}).audience.ages[0].pct") == "50", "ages preserved")

    check(val("__C.splitList('Aesop, Muji ,, Oatly', 2)") == ["Aesop", "Muji"], "splitList max")
    check(val("__C.slug('Maya Chen')") == "maya-chen", "slug")
    check(val("__C.slug('!!!')") == "creator", "slug fallback")
    check(val("__C.escapeHtml(" + json.dumps("<b>&\"x'") + ")") == "&lt;b&gt;&amp;&quot;x&#39;", "escapeHtml")
    check(val("__C.isHexColor('#a1B2c3')") is True, "isHexColor ok")
    check(val("__C.isHexColor('red')") is False, "isHexColor bad")

    payload = val("__C.renderPayload(__C.normalizeKit(__C.blankKit()))")
    check(len(payload["packages"]) == 0, "renderPayload drops empty packages")
    check("basis" not in payload["rates"][0], "renderPayload strips basis")


PATH_CHECKS = [
    ("core.js", None),
    ("ui.js", None),
]


def _ids(tree):
    out = {}
    for el in tree.iter():
        el_id = el.get("id")
        if el_id:
            out[el_id] = out.get(el_id, 0) + 1
    return out


def _resolve_local(url):
    """Map a local URL from the HTML to a file on disk (or None)."""
    if not url or url.startswith(("#", "mailto:", "tel:", "data:", "javascript:")):
        return ""
    if url.startswith("http://") or url.startswith("https://") or url.startswith("//"):
        return ""
    path = url.split("#")[0].split("?")[0]
    if path == "/":
        return os.path.join(TPL_DIR, "index.html")
    if path == "/app":
        return os.path.join(TPL_DIR, "builder.html")
    if path.startswith("/static/"):
        return os.path.join(ROOT, "static", path[len("/static/"):])
    if path.startswith("/samples/"):
        return os.path.join(ROOT, "samples", path[len("/samples/"):])
    if path.startswith("/api/") or path in ("/robots.txt", "/favicon.ico"):
        return ""
    return os.path.join(ROOT, path.lstrip("/"))


def test_pages():
    print("• HTML pages (lxml)")
    pages = {
        "index.html": {"js": ["landing.js", "ui.js"]},
        "builder.html": {"js": ["app.js", "ui.js", "core.js"]},
    }
    for page, meta in pages.items():
        path = os.path.join(TPL_DIR, page)
        src = open(path, encoding="utf-8").read()
        tree = lxml_html.fromstring(src)
        ids = _ids(tree)
        dups = [k for k, v in ids.items() if v > 1]
        check(not dups, f"{page}: duplicate ids {dups}")

        # local links & assets resolve
        for el in tree.iter():
            for attr in ("href", "src"):
                u = el.get(attr)
                if u is None:
                    continue
                if el.tag in ("link", "a", "script", "img"):
                    target = _resolve_local(u)
                    if target:
                        check(os.path.exists(target), f"{page}: missing asset {attr}='{u}'")

        # label[for] -> existing id
        for lab in tree.xpath("//label[@for]"):
            check(lab.get("for") in ids, f"{page}: label for missing id {lab.get('for')}")

        # ids referenced by this page's JS exist in the page
        js_text = ""
        for jf in meta["js"]:
            js_text += open(os.path.join(JS_DIR, jf), encoding="utf-8").read() + "\n"
        refs = set(re.findall(r"getElementById\(\s*['\"]([A-Za-z0-9_-]+)['\"]", js_text))
        refs |= set(re.findall(r"\$\(\s*['\"]([A-Za-z0-9_-]+)['\"]\s*\)", js_text))
        # ids that JS creates dynamically or that only exist on the other page
        dynamic = {
            "toasts", "kw-modal", "kw-checkout-btn", "kw-checkout-msg", "kw-key-form", "kw-key-input",
            "kw-key-btn", "kw-key-msg", "kw-demo-row", "kw-demo-btn", "kw-price-lifetime", "kw-price-monthly",
            "kw-modal-sub",
        }
        shared = {"kw-modal", "kw-checkout-btn", "kw-checkout-msg", "kw-key-form", "kw-key-input",
                  "kw-key-btn", "kw-key-msg", "kw-demo-row", "kw-demo-btn", "kw-price-lifetime",
                  "kw-price-monthly", "kw-modal-sub", "toasts"}
        for r in sorted(refs):
            if r in dynamic and page == "builder.html":
                pass
            if r in shared:
                check(r in ids, f"{page}: modal/toast id '{r}' missing")
                continue
            if page == "index.html" and r not in ids:
                # landing.js only touches index.html ids; ui.js shared ids were checked above
                check(r in ids, f"{page}: id '{r}' referenced by JS but missing")

        # builder-specific: every app.js id must exist
        if page == "builder.html":
            app_js = open(os.path.join(JS_DIR, "app.js"), encoding="utf-8").read()
            app_refs = set(re.findall(r"\$\(\s*['\"]([A-Za-z0-9_-]+)['\"]\s*\)", app_js))
            app_refs |= set(re.findall(r"getElementById\(\s*['\"]([A-Za-z0-9_-]+)['\"]", app_js))
            app_refs |= set(re.findall(r"'(btn-[a-z-]+)'", app_js))
            for r in sorted(app_refs):
                check(r in ids, f"builder.html: id '{r}' used by app.js but missing")

        # data-bind attributes map into the kit shape (spot checks)
        for el in tree.iter():
            db = el.get("data-bind")
            if db:
                check(re.match(r"^(profile|audience|testimonial)(\.[a-zA-Z]+)+$", db) is not None, f"{page}: odd data-bind {db}")

        # CSP: no inline <script> bodies, no inline event handlers
        for sc in tree.iter("script"):
            if sc.get("src"):
                check(not (sc.text or "").strip(), f"{page}: inline script content next to src forbidden by CSP")
        for el in tree.iter():
            for attr in el.attrib:
                if attr.lower().startswith("on"):
                    check(False, f"{page}: inline handler {attr} on <{el.tag}> violates CSP")

        # language + viewport + title
        check(tree.get("lang") == "en", f"{page}: lang=en")
        check(bool(tree.xpath("//meta[@name='viewport']")), f"{page}: viewport meta")
        check(bool(tree.xpath("//title")), f"{page}: title")


def test_css_assets():
    print("• CSS assets")
    css_path = os.path.join(ROOT, "static", "css", "site.css")
    css = open(css_path, encoding="utf-8").read()
    urls = re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css)
    for u in urls:
        if u.startswith("data:"):
            continue
        target = _resolve_local(u)
        check(bool(target) and os.path.exists(target), f"css: missing asset {u}")
    # every class referenced in app.js template strings should exist in CSS
    app_js = open(os.path.join(JS_DIR, "app.js"), encoding="utf-8").read()
    for cls in ["pcard", "pcard__top", "pcard__stats", "gridrow", "gridrow--age", "gridrow--loc",
                "rrow", "rrow__basis", "pkgbox", "theme-chip", "theme-chip__sw", "theme-chip__lock",
                "iconbtn", "toast"]:
        check(("." + cls) in css, f"css: class .{cls} missing")
        check((cls) in app_js or (cls in ("toast",)), f"app.js: class {cls} unused?")


def main():
    test_js_syntax()
    test_core_logic()
    test_pages()
    test_css_assets()
    print(f"\n{checks - len(failures)}/{checks} checks passed")
    if failures:
        print("FAILURES:")
        for f in failures:
            print(" -", f)
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()

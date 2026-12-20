#!/usr/bin/env python3
"""Live-server smoke test.

Boots the real `python3 app.py` on a free localhost port, exercises the site
and API over real HTTP (including concurrent renders), then shuts the server
down and verifies the port is closed again.

Run:  python3 tests/smoke_live.py
Writes a small report to evidence/live_smoke.json.
"""
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def http(method, url, body=None, headers=None, timeout=30):
    h = {"Accept": "*/*"}
    if headers:
        h.update(headers)
    data = None
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        elif isinstance(body, str):
            data = body.encode("utf-8")
        else:
            data = body
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers.items()), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read()


def main():
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({
        "PORT": str(port), "HOST": "127.0.0.1",
        "LICENSE_SECRET": "smoke-test-secret", "RATEKIT_DEV_MODE": "1",
        "PYTHONUNBUFFERED": "1",
    })
    report = {"base": base, "checks": [], "timings_ms": {}, "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)})
        if not cond:
            report["ok"] = False
        print(("  PASS " if cond else "  FAIL ") + name + ((" — " + str(detail)) if detail and not cond else ""))

    proc = subprocess.Popen(
        [sys.executable, "app.py"], cwd=ROOT, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    log_holder = {"text": ""}

    def shutdown():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=6)
        if proc.stdout is not None and not log_holder["text"]:
            try:
                log_holder["text"] = proc.stdout.read() or ""
            except Exception:
                log_holder["text"] = ""

    try:
        # wait for health
        ready = False
        deadline = time.time() + 25
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                st, _, body = http("GET", base + "/api/health", timeout=3)
                if st == 200:
                    ready = True
                    break
            except Exception:
                time.sleep(0.25)
        check("server boots and answers /api/health", ready, "" if ready else "timed out waiting for /api/health")
        if not ready:
            report["ok"] = False
            shutdown()
            return finish(proc, port, report, base, log_holder)

        # static pages & assets
        for path, marker in [("/", "Kitwright"), ("/app", "preview-img")]:
            t0 = time.time()
            st, hdr, body = http("GET", base + path)
            report["timings_ms"]["GET " + path] = round((time.time() - t0) * 1000, 1)
            check(f"GET {path} -> 200 HTML", st == 200 and marker.encode() in body and hdr.get("Content-Type", "").startswith("text/html"), st)
            check(f"CSP header on {path}", "script-src 'self'" in hdr.get("Content-Security-Policy", ""), hdr.get("Content-Security-Policy", ""))

        for path in ["/static/css/site.css", "/static/js/core.js", "/static/js/ui.js", "/static/js/app.js",
                     "/static/js/landing.js", "/static/fonts/InstrumentSerif-Regular.ttf", "/static/fonts/Inter-Regular.ttf",
                     "/static/img/sample-cover.jpg", "/static/img/theme-midnight.jpg", "/static/img/og.jpg",
                     "/static/img/favicon.svg", "/samples/sample-media-kit-editorial.pdf",
                     "/samples/sample-media-kit-midnight.pdf", "/robots.txt"]:
            st, hdr, body = http("GET", base + path)
            check(f"GET {path} -> 200", st == 200 and len(body) > 20, f"{st} len={len(body)}")

        st, hdr, body = http("GET", base + "/api/config")
        cfg = json.loads(body)
        check("GET /api/config", st == 200 and cfg["prices"]["lifetime"] == 19 and len(cfg["themes"]) == 4)
        demo_key = cfg["demo_license_key"]

        st, hdr, body = http("GET", base + "/api/sample")
        kit = json.loads(body)["kit"]
        check("GET /api/sample", st == 200 and kit["profile"]["name"] == "Maya Chen")

        # render: preview single page / all pages
        t0 = time.time()
        st, hdr, body = http("POST", base + "/api/render", {"kit": kit, "format": "preview", "pages": [0]})
        report["timings_ms"]["preview 1 page"] = round((time.time() - t0) * 1000, 1)
        j = json.loads(body)
        check("POST /api/render preview [0]", st == 200 and len(j["pages"]) == 1 and j["theme"]["id"] == "editorial", st)

        t0 = time.time()
        st, hdr, body = http("POST", base + "/api/render", {"kit": kit, "format": "preview"})
        report["timings_ms"]["preview 3 pages"] = round((time.time() - t0) * 1000, 1)
        j = json.loads(body)
        check("POST /api/render preview all pages", st == 200 and len(j["pages"]) == 3, st)

        # pdf free
        t0 = time.time()
        st, hdr, body = http("POST", base + "/api/render", {"kit": kit, "format": "pdf"})
        report["timings_ms"]["pdf"] = round((time.time() - t0) * 1000, 1)
        check("POST /api/render pdf (free) is watermarked",
              st == 200 and body.startswith(b"%PDF") and hdr.get("X-Kitwright-Pro") == "0" and "attachment" in hdr.get("Content-Disposition", ""), st)

        # licence activation -> pro pdf + png
        st, hdr, body = http("POST", base + "/api/license/activate", {"key": demo_key})
        j = json.loads(body)
        check("POST /api/license/activate demo key", st == 200 and j.get("pro") is True and j.get("plan") == "lifetime", st)
        token = j.get("token", "")

        st, hdr, body = http("POST", base + "/api/license/status", {"token": token})
        check("POST /api/license/status -> pro", st == 200 and json.loads(body)["pro"] is True)

        st, hdr, body = http("POST", base + "/api/render", {"kit": kit, "format": "pdf", "token": token})
        check("POST /api/render pdf (pro) has no watermark header",
              st == 200 and hdr.get("X-Kitwright-Pro") == "1" and body.startswith(b"%PDF"), st)

        st, hdr, body = http("POST", base + "/api/render", {"kit": kit, "format": "png", "page": 1, "token": token})
        check("POST /api/render png (pro) page 2", st == 200 and body[:8] == b"\x89PNG\r\n\x1a\n", st)

        st, hdr, body = http("POST", base + "/api/render", {"kit": kit, "format": "png", "page": 0})
        check("POST /api/render png (free) -> 402", st == 402 and json.loads(body)["error"] == "pro_required", st)

        # estimate
        st, hdr, body = http("POST", base + "/api/estimate", {"kit": kit})
        rows = json.loads(body).get("rows", [])
        check("POST /api/estimate -> rows", st == 200 and len(rows) == 6 and rows[0]["price"] == 740, st)

        # error paths
        st, hdr, body = http("GET", base + "/api/nope")
        check("unknown API -> 404 JSON", st == 404 and json.loads(body)["error"] == "not_found", st)
        st, hdr, body = http("POST", base + "/api/license/activate", {"key": "RK-NOPE-NOPE-NOPE-NOPE"})
        check("bad licence -> 400 JSON", st == 400 and json.loads(body)["error"] == "invalid_key", st)

        # concurrency: 8 parallel preview + estimate calls
        results = []
        lock = threading.Lock()

        def worker(i):
            try:
                if i % 2 == 0:
                    k = dict(kit)
                    k["theme"] = "midnight"
                    st_, _, b_ = http("POST", base + "/api/render", {"kit": k, "format": "preview", "pages": [i % 3], "token": token})
                    ok = st_ == 200 and json.loads(b_)["theme"]["id"] == "midnight"
                else:
                    st_, _, b_ = http("POST", base + "/api/estimate", {"kit": kit})
                    ok = st_ == 200 and len(json.loads(b_)["rows"]) == 6
                with lock:
                    results.append(ok)
            except Exception:
                with lock:
                    results.append(False)

        t0 = time.time()
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        report["timings_ms"]["8 concurrent requests"] = round((time.time() - t0) * 1000, 1)
        check("8 concurrent render/estimate requests all 200", all(results) and len(results) == 8, results)

        # server log captured for evidence
        shutdown()
        return finish(proc, port, report, base, log_holder)
    finally:
        shutdown()


def finish(proc, port, report, base, log_holder):
    # verify the port is closed after shutdown
    time.sleep(0.4)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.0)
    closed = s.connect_ex(("127.0.0.1", port)) != 0
    s.close()
    ok = bool(closed)
    report["checks"].append({"name": "port closed after shutdown", "ok": ok, "detail": f"port {port}"})
    print(("  PASS " if ok else "  FAIL ") + "port closed after shutdown")
    out = log_holder.get("text", "")
    report["server_log_tail"] = "\n".join([ln for ln in out.splitlines() if ln.strip()][-12:])
    report["ok"] = report["ok"] and ok
    os.makedirs(os.path.join(ROOT, "evidence"), exist_ok=True)
    with open(os.path.join(ROOT, "evidence", "live_smoke.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    passed = sum(1 for c in report["checks"] if c["ok"])
    print(f"\n{passed}/{len(report['checks'])} live checks passed · timings: {json.dumps(report['timings_ms'])}")
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()

"""One-off check of the TTF gas price sources from a GitHub Actions runner (diagnostic only, changes nothing on the site).

1. Opens the EEX natural gas spot page in headless Chrome and records the data requests the page makes.
2. Replays those requests with plain HTTP (no browser), with and without EEX's Origin/Referer headers.
3. Tries EEX's public NGP TTF CSV files.
4. Tries Yahoo Finance TTF=F (chart endpoint and yfinance).

Writes diagnostics/ttf_source_check.md (summary), .json (raw responses) and ttf_eex_page.png.
"""
import json
import os
import re
import time
import traceback
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_MD = os.path.join(ROOT, "diagnostics", "ttf_source_check.md")
OUT_JSON = os.path.join(ROOT, "diagnostics", "ttf_source_check.json")
OUT_PNG = os.path.join(ROOT, "diagnostics", "ttf_eex_page.png")
PAGE = "https://www.eex.com/en/market-data/natural-gas/spot"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
EEX_HEADERS = {"Origin": "https://www.eex.com", "Referer": "https://www.eex.com/"}
lines, raw = [], {"captured": [], "replays": [], "ngp": {}, "yahoo": {}}


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def get(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", "") if e.headers else "", e.read()
    except Exception as e:   # noqa: BLE001
        return None, "", repr(e).encode()


def browser_capture():
    from playwright.sync_api import sync_playwright
    caps = []

    def on_resp(r):
        rt = r.request.resource_type
        if rt in ("xhr", "fetch") or re.search(r"json|csv|query|gvsi|marketview|getDaily|chart", r.url, re.I):
            try:
                body = r.body().decode("utf-8", "replace")
            except Exception as e:   # noqa: BLE001
                body = f"<no body: {e}>"
            caps.append({"url": r.url, "status": r.status, "type": rt, "ctype": r.headers.get("content-type", ""),
                         "method": r.request.method, "req_headers": dict(r.request.headers), "post": r.request.post_data,
                         "body": body[:200000]})

    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        pg.on("response", on_resp)
        pg.goto(PAGE, wait_until="networkidle", timeout=120000)
        for name in ("Accept all", "Accept All", "Allow all", "Accept", "Alle akzeptieren", "Agree"):
            try:
                pg.get_by_role("button", name=name).first.click(timeout=2500)
                log(f"- clicked cookie button '{name}'")
                break
            except Exception:   # noqa: BLE001
                pass
        pg.wait_for_timeout(5000)
        frames = [f.url for f in pg.frames]
        log(f"- frames on the page: {frames}")
        clicked = False
        for f in pg.frames:
            for sel in ("text=/EEX TTF Natural Gas Spot/i", "text=/^TTF$/", "text=/TTF/"):
                try:
                    f.locator(sel).first.click(timeout=3000)
                    log(f"- clicked '{sel}' in frame {f.url[:80]}")
                    clicked = True
                    break
                except Exception:   # noqa: BLE001
                    pass
            if clicked:
                break
        pg.wait_for_timeout(8000)
        try:
            pg.screenshot(path=OUT_PNG, full_page=True)
        except Exception as e:   # noqa: BLE001
            log(f"- screenshot failed: {e}")
        texts = []
        for f in pg.frames:
            try:
                t = f.locator("body").inner_text(timeout=5000)
                if "TTF" in t:
                    texts.append({"frame": f.url, "text": t[:6000]})
            except Exception:   # noqa: BLE001
                pass
        raw["page_text"] = texts
        b.close()
    return caps


def main():
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
    log(f"# TTF source check · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    log()
    log("## 1. EEX spot page in headless Chrome")
    try:
        caps = browser_capture()
        raw["captured"] = caps
        log(f"- data-like responses captured: {len(caps)}")
        for c in caps:
            log(f"  - {c['status']} {c['method']} {c['type']} {c['ctype'][:30]} · {c['url'][:220]} · {len(c['body'])} chars"
                + (" · mentions TTF" if "TTF" in c["body"] else ""))
    except Exception:   # noqa: BLE001
        log("- browser step failed:\n```\n" + traceback.format_exc()[-1500:] + "\n```")
        caps = []

    log()
    log("## 2. Replaying the data requests with plain HTTP (no browser)")
    seen = set()
    for c in caps:
        u = c["url"]
        if c["method"] != "GET" or u in seen or not (("json" in c["ctype"]) or ("csv" in c["ctype"]) or "TTF" in c["body"]):
            continue
        seen.add(u)
        for label, h in (("plain", {}), ("with EEX Origin/Referer", EEX_HEADERS)):
            st, ct, body = get(u, h)
            txt = body.decode("utf-8", "replace")
            raw["replays"].append({"url": u, "headers": label, "status": st, "ctype": ct, "body": txt[:200000]})
            log(f"- {label}: {st} {ct[:30]} {len(txt)} chars · {u[:160]}")
            log(f"  - starts: `{txt[:160].replace(chr(10), ' ')}`")
        if len(seen) >= 12:
            break

    log()
    log("## 3. EEX NGP TTF CSV files (public downloads)")
    for name, u in (("NGP TTF 60 days", "https://gasandregistry.eex.com/Gas/NGP/TTF_NGP_60_Days.csv"),
                    ("NGP TTF 15 min", "https://gasandregistry.eex.com/Gas/NGP/TTF_NGP_15_Mins.csv")):
        st, ct, body = get(u)
        txt = body.decode("utf-8", "replace")
        raw["ngp"][name] = {"status": st, "body": txt[:100000]}
        log(f"- {name}: {st} {ct[:30]} {len(txt)} chars")
        log("```\n" + "\n".join(txt.splitlines()[:8]) + "\n...\n" + "\n".join(txt.splitlines()[-4:]) + "\n```")

    log()
    log("## 4. Yahoo Finance TTF=F")
    for host in ("query1", "query2"):
        u = f"https://{host}.finance.yahoo.com/v8/finance/chart/TTF=F?range=3mo&interval=1d"
        st, ct, body = get(u)
        txt = body.decode("utf-8", "replace")
        raw["yahoo"][host] = {"status": st, "body": txt[:100000]}
        log(f"- chart endpoint ({host}): {st} {len(txt)} chars")
        try:
            j = json.loads(txt)["chart"]["result"][0]
            ts, cl = j["timestamp"], j["indicators"]["quote"][0]["close"]
            meta = j.get("meta", {})
            log(f"  - currency {meta.get('currency')}, exchange {meta.get('exchangeName')}, timezone {meta.get('exchangeTimezoneName')}")
            for t, c in list(zip(ts, cl))[-8:]:
                log(f"  - {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(t))}: {c}")
        except Exception as e:   # noqa: BLE001
            log(f"  - could not parse: {e}")
    try:
        import yfinance as yf
        h = yf.Ticker("TTF=F").history(period="1mo", interval="1d")
        log(f"- yfinance: {len(h)} rows")
        log("```\n" + h[["Close"]].tail(8).to_string() + "\n```")
        raw["yahoo"]["yfinance"] = h[["Close"]].reset_index().astype(str).values.tolist()
    except Exception as e:   # noqa: BLE001
        log(f"- yfinance failed: {e}")

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=1)
    print("wrote", OUT_MD, OUT_JSON)


if __name__ == "__main__":
    main()

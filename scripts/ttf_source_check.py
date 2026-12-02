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
import sys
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


def eex_api():
    """Second pass: ask EEX's public market-data API (the one the Market Data Hub uses) for the TTF gas spot and index series."""
    import base64
    import datetime as dt
    import urllib.parse
    api = "https://api.eex-group.com/pub"
    log("## A. EEX Market Data Hub code: how it asks for data")
    st, ct, body = get("https://eds.eex-group.com/widgets/pub/lib/v1/templates/customized-solution/marketDataHubTemplate.html")
    src = body.decode("utf-8", "replace")
    for kw in ("table-data", "chart-data", "isRolling", "eodIndex", "deliveryDate", "/pub/market-data/"):
        for m in list(re.finditer(re.escape(kw), src))[:4]:
            log(f"- `{kw}`: `" + src[max(0, m.start() - 250):m.start() + 350].replace(chr(10), " ").replace("`", "'")[:600] + "`")
    log()
    log("## B. TTF products in the EEX list")
    out = {}
    for pricing in ("S", "I"):
        q = base64.b64encode(json.dumps([{"commodity": "NATGAS", "pricing": pricing, "area": "TTF", "product": "All",
                                          "productSpecific": "All", "maturityType": "All"}]).encode()).decode()
        req = urllib.request.Request(f"{api}/customise-widget/filter-data-with-scope?data={urllib.parse.quote(q)}",
                                     data=urllib.parse.urlencode({"data": q}).encode(), method="POST",
                                     headers={"User-Agent": UA, **EEX_HEADERS, "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.loads(r.read())
        except Exception as e:   # noqa: BLE001
            log(f"- pricing {pricing}: failed {e}")
            continue
        rows = [dict(zip(j["header"], d)) for d in j["data"] if "TTF" in json.dumps(d)]
        out[pricing] = rows
        log(f"- pricing {pricing}: {len(j['data'])} rows, {len(rows)} with TTF")
        for r in rows[:60]:
            log(f"  - {json.dumps(r)}")
    raw["eex_products"] = out
    log()
    log("## C. Daily series for each TTF candidate (last 60 days)")
    end = dt.date.today() + dt.timedelta(days=2)
    start = end - dt.timedelta(days=62)
    raw["eex_series"] = []
    tried = set()
    for pricing, rows in out.items():
        for r in rows:
            for rolling in ("true", "false"):
                params = {k: v for k, v in {"shortCode": r.get("shortCode"), "commodity": r.get("commodity"), "pricing": r.get("pricing"),
                                            "area": r.get("area"), "product": r.get("product"), "productSpecific": r.get("productSpecific"),
                                            "maturity": r.get("maturity"), "maturityType": r.get("maturityType"),
                                            "startDate": start.isoformat(), "endDate": end.isoformat(), "isRolling": rolling}.items() if v not in (None, "")}
                u = f"{api}/market-data/table-data?" + urllib.parse.urlencode(params)
                if u in tried:
                    continue
                tried.add(u)
                st, ct, body = get(u, EEX_HEADERS)
                txt = body.decode("utf-8", "replace")
                raw["eex_series"].append({"row": r, "rolling": rolling, "url": u, "status": st, "body": txt[:60000]})
                n = txt.count("],[") + 1 if txt.startswith("{") and '"data":[[' in txt else 0
                log(f"- {st} rolling={rolling} {r.get('shortCode')} | {r.get('product')} | {r.get('productSpecific')} | {r.get('maturityType')} → {n} rows · `{txt[:220]}`")
                if len(tried) > 80:
                    return


def main():
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
    if "--eex-api" in sys.argv:
        log(f"# TTF source check, EEX API pass · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
        try:
            eex_api()
        except Exception:   # noqa: BLE001
            log("- failed:\n```\n" + traceback.format_exc()[-1500:] + "\n```")
        with open(OUT_MD.replace(".md", "_api.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        with open(OUT_JSON.replace(".json", "_api.json"), "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=1)
        return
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

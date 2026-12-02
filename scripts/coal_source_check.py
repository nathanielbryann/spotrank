"""One-off check of the API2 CIF ARA coal futures sources from a GitHub Actions runner (diagnostic only).

1. Yahoo Finance: the monthly MTF contracts (MTF<month code><yy>.NYM) and MTF=F, via yfinance and the chart endpoint.
2. The ECB EUR/USD reference rate.
3. CME's own settlements page for the product (fallback candidate).
4. The M+1 settlement in EUR/t against the manual coal prices in data/fuel_prices.csv.
Writes only aggregate figures and a short sample to diagnostics/coal_source_check.md.
"""
import csv
import datetime as dt
import io
import json
import os
import re
import statistics as st
import time
import traceback
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "diagnostics", "coal_source_check.md")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CODES = "FGHJKMNQUVXZ"
lines = []


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:400]
    except Exception as e:   # noqa: BLE001
        return None, repr(e).encode()


def sym(y, m):
    return f"MTF{CODES[m - 1]}{y % 100:02d}.NYM"


def m_plus(d, k):
    i = d.year * 12 + d.month - 1 + k
    return i // 12, i % 12 + 1


def first_business_day(y, m):
    d = dt.date(y, m, 1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def contract_for(d, k=1):
    """M+k for day d, rolling on the first business day of the month."""
    base = d if d >= first_business_day(d.year, d.month) else d.replace(day=1) - dt.timedelta(days=1)
    return m_plus(base, k)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    log(f"# Coal source check · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    log()
    log("## 1. Yahoo Finance from the runner")
    import yfinance as yf
    today = dt.date.today()
    hist = {}
    months = []
    y, m = m_plus(today, -14)
    for _ in range(18):
        months.append((y, m))
        y, m = m_plus(dt.date(y, m, 1), 1)
    for s in [sym(y, m) for y, m in months] + ["MTF=F"]:
        try:
            h = yf.Ticker(s).history(start="2020-12-01", interval="1d", auto_adjust=False)
        except Exception as e:   # noqa: BLE001
            log(f"- {s}: failed {e}")
            continue
        if h is None or h.empty:
            log(f"- {s}: no rows")
            continue
        rows = {i.date(): (float(r["Close"]), float(r.get("Volume", 0) or 0)) for i, r in h.iterrows()}
        hist[s] = rows
        last = max(rows)
        zero = sum(1 for v in rows.values() if v[1] == 0)
        log(f"- {s}: {len(rows)} rows, {min(rows)} → {last}, last close {rows[last][0]:.2f} vol {rows[last][1]:.0f}; zero-volume days {zero}")
    # second look at the next two contracts, in other ways, to rule out a request problem
    for s in (sym(*m_plus(today, 1)), sym(*m_plus(today, 0)), sym(*m_plus(today, 2))):
        t = yf.Ticker(s)
        for how, call in (("period=1mo", lambda: t.history(period="1mo")), ("period=max", lambda: t.history(period="max")),
                          ("download", lambda: yf.download(s, period="3mo", progress=False, auto_adjust=False))):
            try:
                h = call()
                log(f"- {s} {how}: {0 if h is None else len(h)} rows" + (f", last {h.index[-1].date()} close {float(h['Close'].iloc[-1].squeeze()):.2f}" if h is not None and len(h) else ""))
            except Exception as e:   # noqa: BLE001
                log(f"- {s} {how}: failed {str(e)[:150]}")
        try:
            info = t.get_info()
            log(f"- {s} info: quoteType {info.get('quoteType')}, name {info.get('shortName')}, exchange {info.get('exchange')}")
        except Exception as e:   # noqa: BLE001
            log(f"- {s} info: failed {str(e)[:150]}")
    st_, body = get("https://query1.finance.yahoo.com/v8/finance/chart/" + sym(*m_plus(today, 1)) + "?range=1mo&interval=1d")
    log(f"- chart endpoint {sym(*m_plus(today, 1))}: HTTP {st_}, {body[:120]!r}")

    log()
    log("## 2. ECB EUR/USD reference rate")
    st_, body = get("https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2020-12-01&format=csvdata")
    fx = {}
    if st_ == 200:
        for r in csv.DictReader(io.StringIO(body.decode("utf-8"))):
            try:
                fx[dt.date.fromisoformat(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
            except (KeyError, ValueError):
                pass
    log(f"- HTTP {st_}, {len(fx)} days" + (f", latest {max(fx)} = {fx[max(fx)]} USD per EUR" if fx else ""))

    log()
    log("## 3. CME settlements page (fallback candidate)")
    page = "https://www.cmegroup.com/markets/energy/coal/coal-api-2-cif-ara-argus-mccloskey-futures.settlements.html"
    st_, body = get(page)
    txt = body.decode("utf-8", "replace")
    log(f"- page: HTTP {st_}, {len(txt)} chars, starts `{txt[:120].replace(chr(10), ' ')}`")
    pid = re.search(r'"productId"\s*:\s*"?(\d+)', txt) or re.search(r"productId=(\d+)", txt)
    log(f"- productId in page: {pid.group(1) if pid else 'not found'}")
    for p in ([pid.group(1)] if pid else []) + ["7445", "7426"]:
        u = f"https://www.cmegroup.com/CmeWS/mvc/Settlements/Futures/Settlements/{p}/FUT?strategy=DEFAULT&tradeDate=&pageSize=50"
        st2, b2 = get(u, {"Referer": page, "Accept": "application/json"})
        log(f"- settlements JSON (product {p}): HTTP {st2}, `{b2[:160]!r}`")

    log()
    log("## 4. M+1 settlement in EUR/t vs your manual coal (data/fuel_prices.csv)")
    man = {}
    with open(os.path.join(ROOT, "data", "fuel_prices.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("coal"):
                man[dt.date.fromisoformat(r["date"])] = float(r["coal"])

    def rate(d):
        k = max((x for x in fx if x <= d), default=None)
        return fx[k] if k else None

    for label, k in (("M+1 (next month)", 1), ("M (current month)", 0), ("M+2", 2)):
        diffs = []
        for d, v in man.items():
            s = sym(*contract_for(d, k))
            if s in hist and d in hist[s] and rate(d):
                eur = hist[s][d][0] / rate(d)
                diffs.append((d, v - eur, v, eur, hist[s][d][0], s, hist[s][d][1]))
        if not diffs:
            log(f"- {label}: no overlap")
            continue
        v = [t[1] for t in diffs]
        pct = [t[1] / t[3] * 100 for t in diffs]
        log(f"- {label}: {len(v)} days ({min(t[0] for t in diffs)} → {max(t[0] for t in diffs)}), manual − futures: mean {st.mean(v):+.2f}, "
            f"median {st.median(v):+.2f}, mean |diff| {st.mean(abs(a) for a in v):.2f} €/t ({st.mean(abs(p) for p in pct):.1f}%)")
        if k == 1:
            for d, df, mv, e, u, s, vol in sorted(diffs)[-15:]:
                log(f"  - {d} {d.strftime('%a')}: manual {mv:.2f} €/t · {s} {u:.2f} $/t = {e:.2f} €/t · diff {df:+.2f} · vol {vol:.0f}")
    fr = hist.get("MTF=F")
    if fr:
        v = [man[d] - fr[d][0] / rate(d) for d in man if d in fr and rate(d)]
        if v:
            log(f"- MTF=F (Yahoo's continuous front): {len(v)} days, mean {st.mean(v):+.2f}, mean |diff| {st.mean(abs(a) for a in v):.2f} €/t")
    # manual in USD (implied) vs futures: is the manual a converted USD price?
    log(f"- manual values look converted from USD (4 decimals): e.g. {list(man.items())[-3:]}")


def ice_eex():
    """Second pass: ICE Endex API2 Rotterdam Coal Futures (ATW, product 243) and EEX's market-data API."""
    import base64
    import urllib.parse
    from playwright.sync_api import sync_playwright
    log(f"# Coal source check, ICE and EEX · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    log()
    log("## A. ICE product page in headless Chrome (API2 Rotterdam Coal Futures, ATW)")
    caps = []
    page_url = "https://www.ice.com/products/243/API2-Rotterdam-Coal-Futures/data"
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})

        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch") or "/api/" in r.url:
                try:
                    body = r.body().decode("utf-8", "replace")
                except Exception as e:   # noqa: BLE001
                    body = f"<{e}>"
                caps.append({"url": r.url, "status": r.status, "ctype": r.headers.get("content-type", ""), "body": body})
        pg.on("response", on_resp)
        try:
            resp = pg.goto(page_url, wait_until="networkidle", timeout=90000)
            log(f"- page: HTTP {resp.status if resp else '?'}, title `{pg.title()}`")
        except Exception as e:   # noqa: BLE001
            log(f"- page failed: {e}")
        for name in ("Accept All Cookies", "Accept all", "Accept"):
            try:
                pg.get_by_role("button", name=name).first.click(timeout=2500)
                break
            except Exception:   # noqa: BLE001
                pass
        pg.wait_for_timeout(6000)
        try:
            txt = pg.locator("body").inner_text(timeout=5000)
            log(f"- visible text starts: `{txt[:300].replace(chr(10), ' | ')}`")
        except Exception:   # noqa: BLE001
            pass
        b.close()
    log(f"- data requests captured: {len(caps)}")
    for c in caps[:25]:
        log(f"  - {c['status']} {c['ctype'][:25]} {c['url'][:200]} · `{c['body'][:200]}`")
    log()
    log("## B. ICE endpoints with plain HTTP (no browser)")
    tried = [c["url"] for c in caps if "charting" in c["url"] or "contract" in c["url"]][:6]
    tried += ["https://www.ice.com/api/productguide/charting/contract-data?productId=243&hubId=403",
              "https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=243&hubId=403"]
    market_ids = []
    for u in tried:
        st_, body = get(u, {"Referer": page_url, "Accept": "application/json"})
        t = body.decode("utf-8", "replace")
        log(f"- HTTP {st_} {u[:160]} · `{t[:240]}`")
        market_ids += re.findall(r'"marketId"\s*:\s*(\d+)', t)
    for mid in market_ids[:3]:
        for u in (f"https://www.ice.com/api/productguide/charting/data/historical?marketId={mid}&historicalSpan=2",
                  f"https://www.ice.com/marketdata/api/productguide/charting/data/historical?marketId={mid}&historicalSpan=2"):
            st_, body = get(u, {"Referer": page_url, "Accept": "application/json"})
            log(f"- HTTP {st_} {u} · `{body[:240]!r}`")
    log()
    log("## C. EEX market-data API: is there any coal?")
    q = base64.b64encode(json.dumps([{"commodity": "All", "pricing": "All", "area": "All", "product": "All",
                                      "productSpecific": "All", "maturityType": "All"}]).encode()).decode()
    req = urllib.request.Request("https://api.eex-group.com/pub/customise-widget/filter-data-with-scope?data=" + urllib.parse.quote(q),
                                 data=urllib.parse.urlencode({"data": q}).encode(), method="POST",
                                 headers={"User-Agent": UA, "Origin": "https://www.eex.com", "Referer": "https://www.eex.com/",
                                          "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            j = json.loads(r.read())
        from collections import Counter
        log(f"- {len(j['data'])} products; commodities: {dict(Counter(d[3] for d in j['data']))}")
        hits = [d for d in j["data"] if re.search(r"coal|api ?2|rotterdam|ara", json.dumps(d), re.I)]
        log(f"- rows mentioning coal / API2 / Rotterdam / ARA: {len(hits)}")
        for d in hits[:15]:
            log(f"  - {d[:9]}")
    except Exception as e:   # noqa: BLE001
        log(f"- failed: {e}")


def ice_detail():
    """Third pass: ICE contract list and daily history, compared with the manual coal file."""
    log(f"# Coal source check, ICE detail · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    base = "https://www.ice.com/marketdata/api/productguide/charting"
    st_, body = get(f"{base}/contract-data?productId=517&hubId=681&mode=2")
    cl = json.loads(body)
    log(f"- contract list: HTTP {st_}, {len(cl)} contracts: " + ", ".join(f"{c['marketStrip']} ({c['marketId']}, last {c.get('lastPrice')}, vol {c.get('volume')}, {c.get('lastTime')})" for c in cl[:6]) + " …")
    st_, body = get("https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2024-01-01&format=csvdata")
    fx = {dt.date.fromisoformat(r["TIME_PERIOD"]): float(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(body.decode()))}
    rate = lambda d: fx[max(x for x in fx if x <= d)]   # noqa: E731
    man = {}
    with open(os.path.join(ROOT, "data", "fuel_prices.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("coal"):
                man[dt.date.fromisoformat(r["date"])] = float(r["coal"])
    hist = {}
    for c in cl[:4]:
        for span in (1, 2, 3):
            st_, body = get(f"{base}/data/historical?marketId={c['marketId']}&historicalSpan={span}")
            try:
                bars = json.loads(body)["bars"]
            except Exception:   # noqa: BLE001
                log(f"  - {c['marketStrip']} span {span}: HTTP {st_}, not JSON")
                continue
            days = {dt.datetime.strptime(b[0], "%a %b %d %H:%M:%S %Y").date(): b[1] for b in bars}
            log(f"  - {c['marketStrip']} span {span}: {len(days)} days, {min(days)} → {max(days)}, last {days[max(days)]}")
            if span == 2:
                hist[c["marketStrip"]] = days
    for strip in list(hist)[:2]:
        d = hist[strip]
        log(f"- {strip} last 8 days: " + ", ".join(f"{k} {v}" for k, v in sorted(d.items())[-8:]))
    log("- the Dec26 contract (M+1 for November days) vs your manual coal, in EUR/t at the ECB rate:")
    dec = hist.get("Dec26", {})
    diffs = []
    for d in sorted(man):
        if d in dec and d >= dt.date(2026, 11, 1):
            eur = dec[d] / rate(d)
            diffs.append(man[d] - eur)
            log(f"  - {d} {d.strftime('%a')}: manual {man[d]:.2f} · Dec26 {dec[d]:.2f} $/t = {eur:.2f} €/t · diff {man[d] - eur:+.2f}")
    if diffs:
        log(f"  - mean {st.mean(diffs):+.2f}, mean |diff| {st.mean(abs(x) for x in diffs):.2f} €/t over {len(diffs)} days")
    # whole-year view: manual vs each strip's history (different months ahead), to see the typical spread
    for strip, d in hist.items():
        v = [man[k] - d[k] / rate(k) for k in man if k in d]
        if v:
            log(f"- manual − {strip} over its whole history ({len(v)} days): mean {st.mean(v):+.2f}, mean |diff| {st.mean(abs(x) for x in v):.2f} €/t")


if __name__ == "__main__":
    import sys
    if "--ice-detail" in sys.argv:
        OUT = OUT.replace(".md", "_3.md")
        try:
            ice_detail()
        except Exception:   # noqa: BLE001
            log("```\n" + traceback.format_exc()[-1500:] + "\n```")
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        sys.exit(0)
    if "--ice-eex" in sys.argv:
        OUT = OUT.replace(".md", "_2.md")
        try:
            ice_eex()
        except Exception:   # noqa: BLE001
            log("```\n" + traceback.format_exc()[-1500:] + "\n```")
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        sys.exit(0)
    try:
        main()
    except Exception:   # noqa: BLE001
        log("```\n" + traceback.format_exc()[-1500:] + "\n```")
    finally:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

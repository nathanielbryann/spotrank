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


if __name__ == "__main__":
    try:
        main()
    except Exception:   # noqa: BLE001
        log("```\n" + traceback.format_exc()[-1500:] + "\n```")
    finally:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

"""Daily TTF gas price for the merit-order chart: EEX first, Yahoo Finance as a labelled fallback.

    python scripts/fetch_ttf.py                 # fetch, merge into data/ttf_prices.csv, rebuild site/data/fuel_prices.json
    python scripts/fetch_ttf.py --dry-run       # show what would change, write nothing

Source and pattern (the same as the manual Data Hub export, which matches EEX exactly):
  - EEX TTF Natural Gas Spot, End-of-Day index, from the public market-data API behind eex.com
    (the Market Data Hub). About the last 45 days are available, so every run re-reads them and appends.
  - Day-Ahead (TTFDA): stored on its TRADE date (Mon-Fri); `delivery` is the gas day it is for.
  - Weekend (TTFWE): stored on Saturday and Sunday, the days it delivers.
  - Holiday (TTFBH), if EEX lists one: stored on its delivery day when that day has no day-ahead price.
Fallback, only when EEX fails: Yahoo Finance TTF=F (ICE Endex front-month futures), on its trade date,
only for dates that have no value yet, labelled front-month / yahoo.

Rules: a manual value always wins; an EEX value may replace an earlier automatic one (EEX or Yahoo);
values that are missing, not numeric, zero or negative, or move more than 30% from the previous day
are skipped and logged. If both sources fail nothing changes and the run says so; the build goes on.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ttf_store   # noqa: E402

EEX_API = "https://api.eex-group.com/pub/market-data/table-data"
EEX_HEADERS = {   # the API answers the requests eex.com's own pages make
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Origin": "https://www.eex.com",
    "Referer": "https://www.eex.com/",
}
CONTRACTS = {"TTFDA": "day-ahead", "TTFWE": "weekend", "TTFBH": "holiday"}
MAX_MOVE = 0.30
LOG, WARN = [], []


def log(s):
    print(s, flush=True)
    LOG.append(s)


def warn(s):
    print(f"::warning::{s}", flush=True)
    WARN.append(s)


def eex_series(code, start, end):
    q = {"shortCode": code, "commodity": "NATGAS", "pricing": "S", "area": "TTF", "product": code[3:],
         "startDate": start.isoformat(), "endDate": end.isoformat(), "isRolling": "true"}
    req = urllib.request.Request(EEX_API + "?" + urllib.parse.urlencode(q), headers=EEX_HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read())
    return [dict(zip(j["header"], row)) for row in j.get("data") or []]


def from_eex(today, days_back=45):
    """{date: (price, product, delivery)} in the manual file's pattern, or raise if the day-ahead can't be read."""
    start, end = today - dt.timedelta(days=days_back), today + dt.timedelta(days=3)
    got = {}
    for code, product in CONTRACTS.items():
        try:
            rows = eex_series(code, start, end)
        except Exception as e:   # noqa: BLE001
            if code == "TTFDA":
                raise RuntimeError(f"EEX {code}: {e}") from e
            log(f"- EEX {code}: not available ({e})")
            continue
        n = 0
        for r in rows:
            p, trade, deliv = r.get("settlPx"), r.get("tradeDate"), r.get("deliveryDay")
            if p is None or not trade or not deliv:
                continue
            n += 1
            if product == "day-ahead":
                if dt.date.fromisoformat(trade).weekday() < 5:   # the pattern: weekday rows are trade dates
                    got[trade] = (p, product, deliv)
            elif product == "weekend":
                sat = dt.date.fromisoformat(deliv)
                for d in (sat, sat + dt.timedelta(days=1)):
                    got[d.isoformat()] = (p, product, f"{sat.isoformat()}/{(sat + dt.timedelta(days=1)).isoformat()}")
            else:   # holiday contract: its own delivery day, unless a day-ahead trade date already sits there
                got.setdefault(deliv, (p, product, deliv))
        log(f"- EEX {code} ({product}): {len(rows)} rows, {n} with an end-of-day price")
    if not any(v[1] == "day-ahead" for v in got.values()):
        raise RuntimeError("EEX TTFDA: no day-ahead prices in the reply")
    return got


def from_yahoo():
    """{date: (price, 'front-month', 'front month')} from yfinance (installed on demand)."""
    try:
        import yfinance as yf   # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "yfinance"], check=True, timeout=180)
    import yfinance as yf
    h = yf.Ticker("TTF=F").history(period="1mo", interval="1d")
    out = {}
    for idx, row in h.iterrows():
        d = idx.date()
        if d.weekday() < 5:
            out[d.isoformat()] = (float(row["Close"]), "front-month", "front month")
    if not out:
        raise RuntimeError("Yahoo TTF=F: no rows")
    return out


def checked(cands, rows):
    """Drop values that are missing, not numeric, zero/negative or move >30% from the day before."""
    ok = {}
    for d in sorted(cands):
        p, product, deliv = cands[d]
        try:
            p = float(p)
        except (TypeError, ValueError):
            log(f"- skipped {d}: not a number ({p!r})")
            continue
        if p != p or p <= 0:
            log(f"- skipped {d}: {p} is zero, negative or missing")
            continue
        prev_d = max([x for x in rows if x < d] + [x for x in ok if x < d], default=None)
        prev = ok[prev_d][0] if prev_d in ok else rows[prev_d]["price_eur_mwh"] if prev_d else None
        if prev and abs(p / prev - 1) > MAX_MOVE:
            warn(f"TTF {d}: {p:.3f} skipped, {abs(p / prev - 1):.0%} away from {prev:.3f} on {prev_d} (limit 30%)")
            continue
        ok[d] = (p, product, deliv)
    return ok


def merge(rows, cands, source, overwrite_auto):
    added, updated, kept = [], [], []
    stamp = ttf_store.now_utc()
    for d, (p, product, deliv) in sorted(cands.items()):
        old = rows.get(d)
        if old and old["source"] == "manual":
            if abs(old["price_eur_mwh"] - p) > 0.0005:
                kept.append(f"{d}: kept your {old['price_eur_mwh']:g} ({source} says {p:g})")
            continue
        if old and (not overwrite_auto or (abs(old["price_eur_mwh"] - p) <= 0.0005 and old["source"] == source
                                           and old["product"] == product and old["delivery"] == deliv)):
            continue
        new = {"date": d, "price_eur_mwh": round(p, 4), "product": product, "source": source, "delivery": deliv, "fetched_at": stamp}
        (updated if old else added).append((d, old, new))
        rows[d] = new
    return added, updated, kept


def summary(rows, added, updated, kept, used):
    lines = [f"### TTF gas price · source used: {used}", ""]
    lines.append(f"{len(added)} added, {len(updated)} updated, {len(kept)} manual values kept." if used != "none"
                 else "**Both EEX and Yahoo failed: TTF left unchanged.**")
    for w in WARN:
        lines.append(f"- ⚠️ {w}")
    for k in kept[:10]:
        lines.append(f"- {k}")
    lines += ["", "| date | €/MWh | product | source | delivery | fetched_at |", "|---|---|---|---|---|---|"]
    for d in sorted(rows)[-10:]:
        r = rows[d]
        lines.append(f"| {d} | {r['price_eur_mwh']:g} | {r['product']} | {r['source']} | {r['delivery']} | {r['fetched_at']} |")
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    today = dt.datetime.now(dt.timezone.utc).date()
    rows = ttf_store.read()
    used, added, updated, kept = "none", [], [], []
    try:
        cands = checked(from_eex(today), rows)
        added, updated, kept = merge(rows, cands, "eex", overwrite_auto=True)
        used = "EEX (TTF day-ahead and weekend end-of-day index)"
    except Exception as e:   # noqa: BLE001
        warn(f"EEX failed: {e}. Trying Yahoo Finance TTF=F (front-month futures) as a fallback.")
        try:
            cands = checked(from_yahoo(), rows)
            cands = {d: v for d, v in cands.items() if d not in rows}   # only fill gaps, never replace
            added, updated, kept = merge(rows, cands, "yahoo", overwrite_auto=False)
            used = "Yahoo Finance TTF=F front-month futures (fallback)"
        except Exception as e2:   # noqa: BLE001
            warn(f"Yahoo failed too: {e2}. TTF prices are unchanged; the rest of the build goes on.")
    for d, old, new in updated:
        log(f"- updated {d}: {old['price_eur_mwh']:g} ({old['source']}) -> {new['price_eur_mwh']:g} ({new['source']})")
    summary(rows, added, updated, kept, used)
    if a.dry_run or not (added or updated):
        return
    ttf_store.write(rows)
    import build_fuel_prices
    latest, n = build_fuel_prices.write_site(build_fuel_prices.read_csv(), rows)
    print(f"wrote data/ttf_prices.csv and site/data/fuel_prices.json ({n} days, TTF up to {latest['ttf']})")


if __name__ == "__main__":
    main()

"""One-off check of EEX's EU ETS primary auction files from a GitHub Actions runner (diagnostic only).

Downloads the current-year report and the 2012-2025 archive, shows their layout, the latest EU common
EUA auction, and how auction prices compare with the manual EUA spot prices in data/fuel_prices.csv.
Only aggregate figures and a short sample are written (diagnostics/eua_source_check.md); no auction
data is stored in the repository.
"""
import csv
import datetime as dt
import io
import os
import statistics as st
import time
import traceback
import urllib.error
import urllib.request
import zipfile
from collections import Counter

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "diagnostics", "eua_source_check.md")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
YEAR_URL = "https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-{y}-data.xlsx"
ARCHIVE_URL = ("https://www.eex.com/fileadmin/EEX/Downloads/Markets/Environmentals/EUA_Emission_Spot_Primary_Market_Auction_Report/"
               "Archive_Reports/emission-spot-primary-market-auction-report-2012-2025-data.zip")
lines = []


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, "", e.read()[:300]
    except Exception as e:   # noqa: BLE001
        return None, "", repr(e).encode()


def sheets(blob, label):
    """[(sheet name, header, rows as dicts)] for every sheet that has a header row with a date and a price."""
    wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hi = None
        for i, r in enumerate(rows[:15]):
            cells = [str(c).strip().lower() for c in r if c is not None]
            if any("date" in c for c in cells) and any("price" in c for c in cells):
                hi = i
                break
        log(f"- {label} · sheet '{ws.title}': {len(rows)} rows, header at row {None if hi is None else hi + 1}")
        if hi is None:
            log(f"  - first rows: {[r for r in rows[:4]]}")
            continue
        head = [str(c).strip() if c is not None else f"col{j}" for j, c in enumerate(rows[hi])]
        log(f"  - header: {head}")
        recs = [dict(zip(head, r)) for r in rows[hi + 1:] if any(c is not None for c in r)]
        out.append((ws.title, head, recs))
    return out


def pick(head, *words):
    for h in head:
        if all(w in h.lower() for w in words):
            return h
    return None


def as_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        for f in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return dt.datetime.strptime(v.strip(), f).date()
            except ValueError:
                pass
    return None


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    log(f"# EUA auction source check · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    log()
    log("## 1. Downloads from the runner")
    year = dt.date.today().year
    blobs = {}
    for label, url in ((f"{year} report", YEAR_URL.format(y=year)), (f"{year + 1} report (not out yet?)", YEAR_URL.format(y=year + 1)),
                       ("2012-2025 archive", ARCHIVE_URL)):
        st_, ct, body = get(url)
        log(f"- {label}: HTTP {st_}, {ct[:40]}, {len(body):,} bytes · {url}")
        if st_ == 200:
            blobs[label] = body
        else:
            log(f"  - body starts: `{body[:160]!r}`")
    log()
    log("## 2. Layout")
    allrecs = []
    for label, blob in blobs.items():
        try:
            if label.startswith("2012"):
                z = zipfile.ZipFile(io.BytesIO(blob))
                log(f"- zip members: {z.namelist()}")
                for name in z.namelist():
                    if name.lower().endswith((".xlsx", ".xlsm")):
                        for sh, head, recs in sheets(z.read(name), name):
                            allrecs += [(name, sh, head, r) for r in recs]
            else:
                for sh, head, recs in sheets(blob, label):
                    allrecs += [(label, sh, head, r) for r in recs]
        except Exception:   # noqa: BLE001
            log("  - could not read:\n```\n" + traceback.format_exc()[-800:] + "\n```")
    if not allrecs:
        log("No rows read.")
        return
    # normalise
    norm = []
    heads = Counter()
    for src, sh, head, r in allrecs:
        heads[tuple(head)] += 1
        dcol = pick(head, "date")
        pcol = pick(head, "auction price") or pick(head, "price")
        ncol = pick(head, "auction name") or pick(head, "name")
        ccol = pick(head, "contract") or pick(head, "product")
        d, p = as_date(r.get(dcol)), r.get(pcol)
        if d is None:
            continue
        norm.append({"src": src, "sheet": sh, "date": d, "price": p, "name": str(r.get(ncol) or ""), "contract": str(r.get(ccol) or ""), "raw": r})
    log(f"- header layouts seen: {len(heads)}")
    for h, n in heads.most_common(4):
        log(f"  - {n} rows: {list(h)}")
    log(f"- rows with a date: {len(norm)}, from {min(x['date'] for x in norm)} to {max(x['date'] for x in norm)}")
    recent = [x for x in norm if x["date"].year >= 2024]
    log("- auction names since 2024 (count):")
    for k, n in Counter(x["name"] for x in recent).most_common(20):
        log(f"  - {n} × `{k}`")
    log("- contract/product values since 2024 (count):")
    for k, n in Counter(x["contract"] for x in recent).most_common(10):
        log(f"  - {n} × `{k}`")
    log("- example raw rows (latest 3):")
    for x in sorted(norm, key=lambda x: x["date"])[-3:]:
        log(f"  - `{ {k: (v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v) for k, v in x['raw'].items()} }`")

    def is_eu_common(x):
        n = (x["name"] + " " + x["contract"]).lower()
        return ("euaa" not in n and "ets2" not in n and "aviation" not in n
                and not any(w in n for w in ("german", "germany", "poland", "polish", "northern ireland", " uk ", "united kingdom")))
    eu = {}
    for x in norm:
        if is_eu_common(x) and isinstance(x["price"], (int, float)) and x["price"] > 0:
            eu.setdefault(x["date"], x)
    log()
    log("## 3. Latest EU common EUA auctions")
    for d in sorted(eu)[-6:]:
        x = eu[d]
        log(f"- {d} ({d.strftime('%a')}): €{x['price']} · `{x['name']}` · `{x['contract']}`")
    per_day = Counter(x["date"] for x in norm if x["date"].year >= 2024)
    multi = [d for d, n in per_day.items() if n > 1]
    log(f"- days since 2024 with more than one auction row: {len(multi)} (e.g. {sorted(multi)[-3:]})")

    log()
    log("## 4. Auction price vs your manual EUA spot (data/fuel_prices.csv)")
    man = {}
    with open(os.path.join(ROOT, "data", "fuel_prices.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("eua"):
                man[dt.date.fromisoformat(r["date"])] = float(r["eua"])
    for label, lag in (("same day (spot on the auction day)", 0), ("spot on the trading day before", 1)):
        diffs = []
        for d, x in eu.items():
            if d < dt.date(2024, 1, 1):
                continue
            k = d
            if lag:
                k = max((m for m in man if m < d), default=None)
            if k in man:
                diffs.append((d, man[k] - x["price"], man[k], x["price"]))
        if not diffs:
            log(f"- {label}: no overlap")
            continue
        v = [t[1] for t in diffs]
        q = st.quantiles(v, n=10)
        log(f"- {label}: {len(v)} days, spot − auction: mean {st.mean(v):+.2f}, median {st.median(v):+.2f}, "
            f"mean |diff| {st.mean(abs(a) for a in v):.2f}, p10 {q[0]:+.2f}, p90 {q[-1]:+.2f} €/t")
        for yr in (2024, 2025, 2026):
            vy = [t[1] for t in diffs if t[0].year == yr]
            if vy:
                log(f"  - {yr}: {len(vy)} days, mean {st.mean(vy):+.2f}, median {st.median(vy):+.2f}, mean |diff| {st.mean(abs(a) for a in vy):.2f}")
        if lag == 0:
            log("  - last 15 overlapping days:")
            for d, df, m, a in sorted(diffs)[-15:]:
                log(f"    - {d} {d.strftime('%a')}: spot {m:.2f}, auction {a:.2f}, diff {df:+.2f}")
    no_auction = [d for d in sorted(man) if d.year >= 2025 and d not in eu]
    log(f"- weekdays in 2025-26 with a manual spot price but no EU common auction: {len(no_auction)} (e.g. {[str(d) for d in no_auction[:8]]})")


if __name__ == "__main__":
    try:
        main()
    finally:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

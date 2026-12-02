"""Daily EUA carbon price for the merit-order chart, from EEX's EU ETS primary auction results.

    python scripts/fetch_eua.py              # fetch, check, and (only if the publish switch is on) save + rebuild the site file
    python scripts/fetch_eua.py --dry-run    # never save, whatever the switch says

Source: EEX "Emission Spot Primary Market Auction Report" (official, free download), one file per year:
  https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-<year>-data.xlsx
The current year's file is read on every run; the previous year's is read too in January (or when the new
year's file isn't out yet), from the same address or else from EEX's 2012-<year> archive zip.

Rules (see scripts/eua_store.py for the file):
  - EU ETS1 EUA auctions only: contract T3PA; aviation (EUAA, contract EAA3) and ETS2 are left out; only
    successful auctions with a price. If two run on one day, the EU common auction is used; the row records which.
  - Bidding runs 09:00-11:00 CET. Day D gets the latest auction in the file when the job runs, so a morning
    run carries the day before forward and the afternoon run puts in D's own auction once EEX has published it.
  - Days without an auction carry the last price forward, with carried_forward=yes.
  - From the cutover in data/eua_settings.json only; earlier days keep the manual spot history.
  - A manual value always wins. An auction price replaces an earlier carried-forward or EEX value.
  - Auctions with a missing, non-numeric, zero or negative price, or 30% away from the previous auction, are
    skipped and logged (the price before them is carried forward instead).
  - If the download fails, nothing changes and the run summary says so; the build goes on.
  - Nothing is saved or shown until "publish_eex" is true in data/eua_settings.json.
"""
import argparse
import datetime as dt
import io
import os
import sys
import urllib.error
import urllib.request
import zipfile
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eua_store   # noqa: E402

YEAR_URL = "https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-{y}-data.xlsx"
ARCHIVE_URL = ("https://www.eex.com/fileadmin/EEX/Downloads/Markets/Environmentals/EUA_Emission_Spot_Primary_Market_Auction_Report/"
               "Archive_Reports/emission-spot-primary-market-auction-report-2012-{y}-data.zip")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MAX_MOVE = 0.30
ZONE_NAMES = {"EU": "EU common", "DE": "Germany", "PL": "Poland", "XI": "Northern Ireland", "NIR": "Northern Ireland"}
LOG, WARN = [], []


def log(s):
    print(s, flush=True)
    LOG.append(s)


def warn(s):
    print(f"::warning::{s}", flush=True)
    WARN.append(s)


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def parse(blob):
    """Auction rows from one year's workbook: [{date, time, name, zone, contract, status, price}]."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        if "ets2" in ws.title.lower():
            continue
        rows = list(ws.iter_rows(values_only=True))
        hi = next((i for i, r in enumerate(rows[:15])
                   if any(str(c).strip().lower() == "date" for c in r if c is not None)
                   and any("auction price" in str(c).lower() for c in r if c is not None)), None)
        if hi is None:
            continue
        head = [str(c).strip() if c is not None else "" for c in rows[hi]]
        col = lambda *ws_: next((i for i, h in enumerate(head) if all(w in h.lower() for w in ws_)), None)   # noqa: E731
        ci = {"date": col("date"), "time": col("time"), "name": col("auction name"), "contract": col("contract"),
              "status": col("status"), "price": col("auction price"), "zone": col("zone")}
        if ci["zone"] is None:
            ci["zone"] = col("country")
        for r in rows[hi + 1:]:
            get = lambda k: r[ci[k]] if ci[k] is not None and ci[k] < len(r) else None   # noqa: E731
            d = get("date")
            if isinstance(d, dt.datetime):
                d = d.date()
            if not isinstance(d, dt.date):
                continue
            out.append({"date": d, "time": get("time"), "name": str(get("name") or "").strip(), "zone": str(get("zone") or "").strip(),
                        "contract": str(get("contract") or "").strip(), "status": str(get("status") or "").strip().lower(),
                        "price": get("price"), "sheet": ws.title})
    return out


def year_rows(y):
    """Rows for year y: its own file, or else its member in EEX's archive zip."""
    try:
        return parse(download(YEAR_URL.format(y=y))), f"{y} file"
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    for last in (y, y + 1):
        try:
            z = zipfile.ZipFile(io.BytesIO(download(ARCHIVE_URL.format(y=last))))
        except urllib.error.HTTPError:
            continue
        name = next((n for n in z.namelist() if n.endswith(f"-{y}-data.xlsx")), None)
        if name:
            return parse(z.read(name)), f"{y} from the 2012-{last} archive"
    raise RuntimeError(f"no EEX auction file for {y} (neither the year file nor an archive)")


def ets1_auctions(rows):
    """{date: (price, auction label, zone)}: EU ETS1 EUA (T3PA) only, successful, EU common preferred."""
    by_day = {}
    for r in rows:
        n = f"{r['name']} {r['contract']} {r['sheet']}".lower()
        if r["contract"].upper().startswith("EAA") or "euaa" in n or "aviation" in n or "ets2" in n:
            continue
        if r["contract"] and r["contract"].upper() != "T3PA":
            continue
        if r["status"] and r["status"] != "successful":
            continue
        by_day.setdefault(r["date"], []).append(r)
    out = {}
    for d, rs in by_day.items():
        rs.sort(key=lambda r: (r["zone"] != "EU", "cap3 eu" not in r["name"].lower()))
        r = rs[0]
        zone = r["zone"] or ("EU" if r["name"].lower().endswith(" eu") else "")
        label = f"{ZONE_NAMES.get(zone, zone or 'auction')} ({r['name']})"
        if len(rs) > 1:
            label += f"; also that day: {', '.join(x['name'] for x in rs[1:])}"
        out[d] = (r["price"], label, zone)
    return out


def checked(auctions):
    """Drop auctions whose price is missing, not numeric, zero or negative, or 30% away from the previous auction."""
    ok, prev = {}, None
    for d in sorted(auctions):
        p, label, zone = auctions[d]
        try:
            p = float(p)
        except (TypeError, ValueError):
            log(f"- skipped the {d} auction: price is not a number ({p!r})")
            continue
        if p != p or p <= 0:
            log(f"- skipped the {d} auction: price {p} is zero, negative or missing")
            continue
        if prev and abs(p / prev[1] - 1) > MAX_MOVE:
            warn(f"EUA auction {d}: €{p:.2f} skipped, {abs(p / prev[1] - 1):.0%} away from €{prev[1]:.2f} on {prev[0]} (limit 30%)")
            continue
        ok[d] = (p, label, zone)
        prev = (d, p)
    return ok


def daily(auctions, start, end, stamp):
    """One row per calendar day from start to end: the latest auction on or before that day."""
    days, keys, j, last = {}, sorted(auctions), 0, None
    d = start
    while d <= end:
        while j < len(keys) and keys[j] <= d:
            last = keys[j]
            j += 1
        if last is not None:
            p, label, _ = auctions[last]
            days[d.isoformat()] = {"date": d.isoformat(), "price_eur_t": round(p, 4), "product": "auction", "source": "eex",
                                   "auction_date": last.isoformat(), "auction": label,
                                   "carried_forward": "yes" if last < d else "no", "fetched_at": stamp}
        d += dt.timedelta(days=1)
    return days


def merge(rows, auto):
    added, updated, kept = [], [], []
    for d, new in sorted(auto.items()):
        old = rows.get(d)
        if old and old["source"] == "manual":
            if abs(old["price_eur_t"] - new["price_eur_t"]) > 0.005:
                kept.append(f"{d}: kept your {old['price_eur_t']:g} (EEX auction says {new['price_eur_t']:g})")
            continue
        if old and all(str(old.get(k)) == str(new.get(k)) for k in ("price_eur_t", "auction_date", "auction", "carried_forward")) \
                and abs(old["price_eur_t"] - new["price_eur_t"]) <= 0.005:
            continue
        (updated if old else added).append((d, old, new))
        rows[d] = new
    return added, updated, kept


def summary(rows, auto, added, updated, kept, ok, publish, saved):
    head = "### EUA carbon price (EEX EU ETS1 primary auctions)"
    lines = [head, ""]
    if not ok:
        lines.append("**Download or reading failed: EUA left unchanged.**")
    else:
        lines.append(f"{len(added)} added, {len(updated)} updated, {len(kept)} manual values kept."
                     + ("" if publish else " **Publish switch is off (data/eua_settings.json): nothing saved or shown on the site; "
                        "the rows below are what would be used.**"))
    for w in WARN:
        lines.append(f"- ⚠️ {w}")
    for k in kept[:10]:
        lines.append(f"- {k}")
    show = rows if saved else {**rows, **{d: r for d, r in auto.items() if rows.get(d, {}).get("source") != "manual"}}
    lines += ["", "| date | €/t | product | source | auction date | auction | carried forward |", "|---|---|---|---|---|---|---|"]
    for d in sorted(show)[-10:]:
        r = show[d]
        lines.append(f"| {d} | {r['price_eur_t']:g} | {r['product']} | {r['source']} | {r['auction_date']} | {r['auction']} | {r['carried_forward']} |")
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


def today_cet():
    return dt.datetime.now(ZoneInfo("Europe/Berlin")).date()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = eua_store.settings()
    publish = cfg["publish_eex"] and not a.dry_run
    today = today_cet()
    start = dt.date.fromisoformat(cfg["cutover"])
    rows = eua_store.read()
    auto, added, updated, kept, ok = {}, [], [], [], False
    if start > today:
        log(f"- cutover {start} is in the future: nothing to do yet")
        ok = True
    else:
        try:
            raw = []
            # every year from the cutover on (plus the year before in January, for the price to carry into the new year)
            years = set(range(start.year, today.year + 1)) | ({today.year - 1} if today.month == 1 else set())
            for y in sorted(years):
                try:
                    r, where = year_rows(y)
                    raw += r
                    log(f"- read {len(r)} auction rows ({where})")
                except Exception as e:   # noqa: BLE001
                    if y == today.year and today.month == 1:   # the new year's file may not be out yet in early January
                        log(f"- {y}: no file yet ({e}); carrying {y - 1}'s last auction forward")
                        continue
                    raise
            auctions = checked(ets1_auctions(raw))
            if not auctions:
                raise RuntimeError("no EU ETS1 EUA auctions found in the file")
            latest = max(auctions)
            log(f"- latest auction: {latest} · €{auctions[latest][0]:.2f} · {auctions[latest][1]}")
            auto = daily(auctions, start, today, eua_store.now_utc())
            added, updated, kept = merge(rows, auto)
            ok = True
        except Exception as e:   # noqa: BLE001
            warn(f"EUA auction prices could not be read from EEX: {e}. EUA is unchanged; the rest of the build goes on.")
    saved = bool(ok and publish and (added or updated))
    summary(rows, auto, added, updated, kept, ok, publish, saved)
    if not saved:
        return
    eua_store.write(rows)
    import build_fuel_prices
    latest, n = build_fuel_prices.write_site(build_fuel_prices.read_csv())
    print(f"wrote data/eua_prices.csv and site/data/fuel_prices.json ({n} days, EUA up to {latest['eua']})")


if __name__ == "__main__":
    main()

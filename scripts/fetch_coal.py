"""Daily API2 CIF ARA coal price for the merit-order chart, from ICE's API2 Rotterdam Coal Futures (ATW).

    python scripts/fetch_coal.py              # fetch, merge into data/coal_prices.csv, rebuild site/data/fuel_prices.json
    python scripts/fetch_coal.py --dry-run    # show what would change, write nothing

Source: ICE Futures Europe, API2 Rotterdam Coal Futures (cash-settled on the Argus/McCloskey API2 index), from
the public data behind ice.com's product page: the contract list (last price, time, the day's volume) and each
contract's daily history (about 3 months per request). Prices are USD/t.

Rules (see scripts/coal_store.py for the file):
  - The next-month contract (M+1) as the spot proxy, rolling to the new M+1 on the first business day of each
    month (data/coal_settings.json: months_ahead).
  - One row per calendar day from the cutover: the latest settlement on or before that day. A day with no
    settlement of its own (weekends, holidays, today before ICE has published) carries the last one forward,
    flagged carried_forward; a later run replaces it once the day's settlement is out.
  - USD/t, the ECB EUR/USD reference rate (latest on or before the trade date) and EUR/t are all stored.
  - Volume: ICE only reports the current day's volume, so each run records it against that day (the last run
    of the day wins); days with zero volume and days whose settlement equals the day before are flagged.
  - A manual value always wins; a newer ICE value may replace an earlier automatic one.
  - Settlements that are missing, not numeric, zero or negative, or 30% away from the day before are skipped
    and logged. If ICE or the ECB fails, nothing changes and the run summary says so; the build goes on.
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coal_store   # noqa: E402

ICE = "https://www.ice.com/marketdata/api/productguide/charting"
ICE_LIST = f"{ICE}/contract-data?productId=517&hubId=681&mode=2"   # API2 Rotterdam Coal Futures (ATW), product page 243
ECB = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A"
VOLUME = os.path.join(coal_store.ROOT, "data", "coal_volume.json")   # {contract: {trade date: lots}}, the day's volume as last seen
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MAX_MOVE = 0.30
LOG, WARN = [], []


def log(s):
    print(s, flush=True)
    LOG.append(s)


def warn(s):
    print(f"::warning::{s}", flush=True)
    WARN.append(s)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, text/csv, */*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def first_business_day(y, m):
    d = dt.date(y, m, 1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def contract_for(d, ahead=1):
    """'Jan27' for a day in December (M+1), rolling on the first business day of the month."""
    base = d if d >= first_business_day(d.year, d.month) else d.replace(day=1) - dt.timedelta(days=1)
    i = base.year * 12 + base.month - 1 + ahead
    return f"{MONTHS[i % 12]}{(i // 12) % 100:02d}"


def ice_contracts():
    """{strip: {marketId, volume, lastTime}} for the monthly contracts."""
    out = {}
    for c in json.loads(get(ICE_LIST)):
        s = c.get("marketStrip", "")
        if re.fullmatch(r"[A-Z][a-z]{2}\d{2}", s):
            out[s] = c
    if not out:
        raise RuntimeError("ICE contract list is empty")
    return out


def ice_history(market_id):
    """{trade date: settlement in USD/t} for about the last three months."""
    j = json.loads(get(f"{ICE}/data/historical?marketId={market_id}&historicalSpan=1"))
    return {dt.datetime.strptime(b[0], "%a %b %d %H:%M:%S %Y").date(): b[1] for b in j.get("bars") or []}


def ecb_rates(since):
    txt = get(f"{ECB}?startPeriod={since.isoformat()}&format=csvdata").decode("utf-8")
    rates = {}
    for r in csv.DictReader(io.StringIO(txt)):
        try:
            rates[dt.date.fromisoformat(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
        except (KeyError, ValueError):
            pass
    if not rates:
        raise RuntimeError("ECB returned no EUR/USD rates")
    return rates


def load_volume():
    try:
        with open(VOLUME, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def checked(series):
    """Drop settlements that are missing, not numeric, zero/negative or 30% away from the day before."""
    ok, prev = {}, None
    for d in sorted(series):
        v = series[d]
        try:
            v = float(v)
        except (TypeError, ValueError):
            log(f"- skipped {d}: settlement is not a number ({v!r})")
            continue
        if v != v or v <= 0:
            log(f"- skipped {d}: settlement {v} is zero, negative or missing")
            continue
        if prev and abs(v / prev[1] - 1) > MAX_MOVE:
            warn(f"coal {d}: ${v:.2f} skipped, {abs(v / prev[1] - 1):.0%} away from ${prev[1]:.2f} on {prev[0]} (limit 30%)")
            continue
        ok[d] = v
        prev = (d, v)
    return ok


def daily(start, end, ahead, hist, rates, volume, stamp):
    """One row per calendar day: the M+1 contract's latest settlement on or before the day, with flags."""
    out = {}
    d = start
    while d <= end:
        c = contract_for(d, ahead)
        h = hist.get(c)
        if h:
            past = [t for t in h if t <= d]
            if past:
                t = max(past)
                usd = h[t]
                fx_day = max((x for x in rates if x <= t), default=None)
                if fx_day is not None:
                    fx = rates[fx_day]
                    flags = []
                    if t < d:
                        flags.append("carried_forward")
                    before = [x for x in h if x < t]
                    if before and abs(h[max(before)] - usd) < 1e-9:
                        flags.append("unchanged")
                    vol = volume.get(c, {}).get(t.isoformat())
                    if vol is not None and float(vol) == 0:
                        flags.append("zero_volume")
                    out[d.isoformat()] = {"date": d.isoformat(), "price_eur_t": round(usd / fx, 4), "price_usd_t": usd, "usd_per_eur": fx,
                                          "contract": c, "trade_date": t.isoformat(), "volume": "" if vol is None else str(vol),
                                          "flags": ";".join(flags), "source": "ice", "fetched_at": stamp}
        d += dt.timedelta(days=1)
    return out


def merge(rows, auto):
    added, updated, kept = [], [], []
    def norm(r):
        num = lambda v: "" if v in (None, "") else f"{float(v):.4f}"   # noqa: E731
        return (num(r["price_eur_t"]), num(r.get("price_usd_t")), num(r.get("usd_per_eur")), r.get("contract") or "",
                r.get("trade_date") or "", str(r.get("volume") or ""), r.get("flags") or "")
    for d, new in sorted(auto.items()):
        old = rows.get(d)
        if old and old["source"] == "manual":
            if abs(old["price_eur_t"] - new["price_eur_t"]) > 0.005:
                kept.append(f"{d}: kept your {old['price_eur_t']:g} (ICE says {new['price_eur_t']:g})")
            continue
        if old and norm(old) == norm(new):
            continue
        (updated if old else added).append((d, old, new))
        rows[d] = new
    return added, updated, kept


def summary(rows, added, updated, kept, ok):
    lines = ["### Coal API2 CIF ARA (ICE API2 Rotterdam Coal Futures, M+1)", ""]
    lines.append(f"{len(added)} added, {len(updated)} updated, {len(kept)} manual values kept." if ok
                 else "**ICE or the ECB failed: coal left unchanged.**")
    for w in WARN:
        lines.append(f"- ⚠️ {w}")
    for k in kept[:10]:
        lines.append(f"- {k}")
    lines += ["", "| date | €/t | $/t | USD per EUR | contract | trade date | volume | flags | source |",
              "|---|---|---|---|---|---|---|---|---|"]
    for d in sorted(rows)[-10:]:
        r = rows[d]
        lines.append(f"| {d} | {r['price_eur_t']:g} | {r.get('price_usd_t', '')} | {r.get('usd_per_eur', '')} | {r.get('contract', '')} | "
                     f"{r.get('trade_date', '')} | {r.get('volume', '')} | {r.get('flags', '')} | {r['source']} |")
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
    cfg = coal_store.settings()
    start, ahead = dt.date.fromisoformat(cfg["cutover"]), int(cfg.get("months_ahead", 1))
    today = today_cet()
    rows, volume = coal_store.read(), load_volume()
    added, updated, kept, ok, vol_changed = [], [], [], False, False
    try:
        contracts = ice_contracts()
        # the day's volume so far, per contract: ICE's figure if its last trade was today (GMT), else 0 so far
        today_utc = dt.datetime.now(dt.timezone.utc).date().isoformat()
        watch = {contract_for(today, k) for k in range(ahead, ahead + 2)}   # this M+1 and the next one
        relevant = watch | {contract_for(today - dt.timedelta(days=k), ahead) for k in range(63)}   # contracts the last two months used
        before = len(volume)
        volume = {s: v for s, v in volume.items() if s in relevant}
        vol_changed = len(volume) != before
        for s, c in contracts.items():
            if s not in watch:
                continue
            m = re.match(r"(\d{2})/(\d{2})/(\d{4})", c.get("lastTime") or "")
            last_day = f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else None
            # ICE's volume is the current day's; a contract with no last trade today has traded nothing yet,
            # unless ICE gives a volume without a time (block trades), which then counts for today
            vol = (c.get("volume") or 0) if last_day in (today_utc, None) else 0
            if volume.setdefault(s, {}).get(today_utc) != vol:
                volume[s][today_utc] = vol
                vol_changed = True
        # the contracts the days from the cutover need (expired ones are gone from ICE; their days stay as saved)
        needed = sorted({contract_for(start + dt.timedelta(days=i), ahead) for i in range((today - start).days + 1)})
        hist = {}
        for s in needed:
            if s not in contracts:
                log(f"- {s}: no longer listed at ICE (expired); its days keep what was saved")
                continue
            hist[s] = checked(ice_history(contracts[s]["marketId"]))
            last = max(hist[s]) if hist[s] else None
            log(f"- ICE {s}: {len(hist[s])} settlements" + (f", latest {last} ${hist[s][last]}" if last else ""))
        rates = ecb_rates(start - dt.timedelta(days=14))
        log(f"- ECB EUR/USD: latest {max(rates)} = {rates[max(rates)]}")
        auto = daily(start, today, ahead, hist, rates, volume, coal_store.now_utc())
        added, updated, kept = merge(rows, auto)
        ok = True
    except Exception as e:   # noqa: BLE001
        warn(f"coal prices could not be read: {e}. Coal is unchanged; the rest of the build goes on.")
    for d, old, new in updated:
        if old["price_eur_t"] != new["price_eur_t"] or old.get("trade_date") != new["trade_date"]:
            log(f"- updated {d}: {old['price_eur_t']:g} ({old.get('trade_date') or old['source']}) -> {new['price_eur_t']:g} ({new['trade_date']})")
    summary(rows, added, updated, kept, ok)
    if a.dry_run:
        return
    if vol_changed:   # keep about two months of daily volumes
        cut = (today - dt.timedelta(days=62)).isoformat()
        volume = {s: {d: v for d, v in days.items() if d >= cut} for s, days in volume.items()}
        volume = {s: days for s, days in volume.items() if days}
        with open(VOLUME, "w", encoding="utf-8") as f:
            json.dump(volume, f, indent=1, sort_keys=True)
    if not (added or updated):
        return
    coal_store.write(rows)
    import build_fuel_prices
    latest, n = build_fuel_prices.write_site(build_fuel_prices.read_csv())
    print(f"wrote data/coal_prices.csv and site/data/fuel_prices.json ({n} days, coal up to {latest['coal']})")


if __name__ == "__main__":
    main()

"""The coal price file, data/coal_prices.csv (API2 CIF ARA), and its settings, data/coal_settings.json.

Columns: date, price_eur_t, price_usd_t, usd_per_eur, contract, trade_date, volume, flags, source, fetched_at

  - Up to the cutover (data/coal_settings.json): your manual coal history (EUR/t), one row per trading day,
    source=manual.
  - From the cutover: the ICE API2 Rotterdam Coal Futures (ATW) next-month contract (M+1; it rolls to the new
    M+1 on the first business day of each month), one row per calendar day: the latest daily settlement on or
    before that day, in USD/t, the ECB EUR/USD reference rate used, and EUR/t. `contract` is the month
    (e.g. Jan27), `trade_date` the day it settled, `volume` ICE's traded lots that day when the job saw them.
  - flags (semicolon-separated): carried_forward (no settlement for this day yet or at all, e.g. weekends),
    zero_volume, unchanged (same settlement as the trading day before).
  - A manual value always wins over an automatic or carried-forward one.
"""
import csv
import datetime as dt
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "coal_prices.csv")
SETTINGS = os.path.join(ROOT, "data", "coal_settings.json")
FIELDS = ["date", "price_eur_t", "price_usd_t", "usd_per_eur", "contract", "trade_date", "volume", "flags", "source", "fetched_at"]


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def settings():
    with open(SETTINGS, encoding="utf-8") as f:
        return json.load(f)


def read():
    rows = {}
    if os.path.exists(PATH):
        with open(PATH, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                r["price_eur_t"] = float(r["price_eur_t"])
                rows[r["date"]] = r
    return rows


def _fmt(v, dp=4):
    if v in (None, ""):
        return ""
    return f"{float(v):.{dp}f}".rstrip("0").rstrip(".")


def write(rows):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for d in sorted(rows):
            r = dict(rows[d])
            r["price_eur_t"] = _fmt(r["price_eur_t"])
            for k in ("price_usd_t", "usd_per_eur"):
                r[k] = _fmt(r.get(k))
            w.writerow({k: r.get(k, "") if r.get(k) is not None else "" for k in FIELDS})
    os.replace(tmp, PATH)


def merge_manual(rows, values, fetched_at=None):
    """Put uploaded coal values (EUR/t) in; they replace anything on the same date. Returns (added, changed list)."""
    fetched_at = fetched_at or now_utc()
    added, changed = 0, []
    for d, v in sorted(values.items()):
        old = rows.get(d)
        if old is None:
            added += 1
        elif abs(old["price_eur_t"] - v) > 1e-6 or old["source"] != "manual":
            changed.append((d, old["price_eur_t"], v, old["source"]))
        if old is None or abs(old["price_eur_t"] - v) > 1e-6 or old["source"] != "manual":
            rows[d] = {"date": d, "price_eur_t": float(v), "price_usd_t": "", "usd_per_eur": "", "contract": "", "trade_date": "",
                       "volume": "", "flags": "", "source": "manual", "fetched_at": fetched_at}
    return added, changed

"""The EUA carbon price file, data/eua_prices.csv, and its publish switch, data/eua_settings.json.

Columns: date, price_eur_t, product, source, auction_date, auction, carried_forward, fetched_at

  - Up to the cutover (data/eua_settings.json, "cutover"): your manual EUA spot history, one row per
    trading day, source=manual, product=spot.
  - From the cutover: EEX EU ETS1 primary auction clearing prices (contract T3PA, not aviation EUAA, not
    ETS2), one row per calendar day. Each day gets the latest auction published before the run; days
    without an auction carry the last price forward (carried_forward=yes). `auction` is the auction used
    (EU common is preferred if two ever run on one day).
  - A manual value always wins over an automatic or carried-forward one.

EEX's terms ask for EEX AG's permission before systematic republication, so automatic values are only
stored and shown when data/eua_settings.json has "publish_eex": true. While it is false, the daily job
rebuilds the series from EEX's files, checks it and reports it in the run summary, and saves nothing.
"""
import csv
import datetime as dt
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "eua_prices.csv")
SETTINGS = os.path.join(ROOT, "data", "eua_settings.json")
FIELDS = ["date", "price_eur_t", "product", "source", "auction_date", "auction", "carried_forward", "fetched_at"]


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def settings():
    with open(SETTINGS, encoding="utf-8") as f:
        s = json.load(f)
    return {"publish_eex": bool(s.get("publish_eex")), "cutover": s.get("cutover", "2099-01-01")}


def read():
    rows = {}
    if os.path.exists(PATH):
        with open(PATH, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                r["price_eur_t"] = float(r["price_eur_t"])
                rows[r["date"]] = r
    return rows


def write(rows):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for d in sorted(rows):
            r = dict(rows[d])
            r["price_eur_t"] = f"{r['price_eur_t']:.4f}".rstrip("0").rstrip(".")
            w.writerow({k: r.get(k, "") or "" for k in FIELDS})
    os.replace(tmp, PATH)


def visible(rows, publish=None):
    """The rows the site may show: manual always, EEX only when the switch is on."""
    publish = settings()["publish_eex"] if publish is None else publish
    return {d: r for d, r in rows.items() if r["source"] == "manual" or publish}


def merge_manual(rows, values, fetched_at=None):
    """Put uploaded EUA spot values in; they replace anything on the same date. Returns (added, changed list)."""
    fetched_at = fetched_at or now_utc()
    added, changed = 0, []
    for d, v in sorted(values.items()):
        old = rows.get(d)
        if old is None:
            added += 1
        elif abs(old["price_eur_t"] - v) > 1e-6 or old["source"] != "manual":
            changed.append((d, old["price_eur_t"], v, old["source"]))
        if old is None or abs(old["price_eur_t"] - v) > 1e-6 or old["source"] != "manual":
            rows[d] = {"date": d, "price_eur_t": float(v), "product": "spot", "source": "manual", "auction_date": "",
                       "auction": "", "carried_forward": "", "fetched_at": fetched_at}
    return added, changed

"""The TTF gas price file, data/ttf_prices.csv: one row per day, with where each value came from.

Columns: date, price_eur_mwh, product, source, delivery, fetched_at

Dates follow the pattern of the EEX end-of-day index as the manual Data Hub export has it (and as the site
has always used it):
  - Monday to Friday: the TTF Day-Ahead end-of-day price on its TRADE date (Monday's row is the price for
    Tuesday's gas; Friday's row is the price for Monday's gas). `delivery` gives the gas day when known.
  - Saturday and Sunday: the TTF Weekend end-of-day price (traded on Friday), on both delivery days.
  - Holidays: left as EEX publishes them; a day with no price falls back to the day before on the site.

product: day-ahead | weekend | holiday | front-month
source:  eex (automatic) | yahoo (automatic fallback, front-month futures) | manual (your upload; always wins)
"""
import csv
import datetime as dt
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "ttf_prices.csv")
FIELDS = ["date", "price_eur_mwh", "product", "source", "delivery", "fetched_at"]
AUTO = ("eex", "yahoo")

# How each (product, source) is named on the site
LABELS = {
    ("day-ahead", "eex"): "TTF day-ahead, EEX",
    ("weekend", "eex"): "TTF weekend, EEX",
    ("holiday", "eex"): "TTF holiday, EEX",
    ("day-ahead", "manual"): "TTF day-ahead, EEX (manual upload)",
    ("weekend", "manual"): "TTF weekend, EEX (manual upload)",
    ("front-month", "yahoo"): "TTF front-month futures, Yahoo Finance (fallback)",
}


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def guess_product(date):
    """For uploaded values: weekend days carry the weekend contract, other days the day-ahead."""
    return "weekend" if dt.date.fromisoformat(date).weekday() >= 5 else "day-ahead"


def read():
    rows = {}
    if os.path.exists(PATH):
        with open(PATH, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                r["price_eur_mwh"] = float(r["price_eur_mwh"])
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
            r["price_eur_mwh"] = f"{r['price_eur_mwh']:.4f}".rstrip("0").rstrip(".")
            w.writerow({k: r.get(k, "") or "" for k in FIELDS})
    os.replace(tmp, PATH)


def merge_manual(rows, values, fetched_at=None):
    """Put uploaded values in; they replace anything on the same date. Returns (added, changed list)."""
    fetched_at = fetched_at or now_utc()
    added, changed = 0, []
    for d, v in sorted(values.items()):
        old = rows.get(d)
        if old is None:
            added += 1
        elif abs(old["price_eur_mwh"] - v) > 1e-6 or old["source"] != "manual":
            changed.append((d, old["price_eur_mwh"], v, old["source"]))
        if old is None or abs(old["price_eur_mwh"] - v) > 1e-6 or old["source"] != "manual":
            rows[d] = {"date": d, "price_eur_mwh": float(v), "product": guess_product(d), "source": "manual",
                       "delivery": "", "fetched_at": fetched_at}
    return added, changed

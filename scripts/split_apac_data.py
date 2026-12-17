"""Split the Asia-Pacific data files for the page, so it loads only what it needs.

    site/data/apac_prices.json -> site/data/split/apac-prices-meta.json   (everything but the daily data, plus years)
                                  site/data/split/apac-prices-YYYY.json   (days, status, extra and fx of one year)
    site/data/apac_gen.json    -> site/data/split/apac-gen-index.json     (each area without its days, plus n)
                                  site/data/split/apac-gen-<AREA>.json    ({"days": {...}} of one area)

The full files stay as they are (the fetchers, the daily issue and the backfill read and write them); the split copies
are made in the deploy run, right before the site is uploaded, and are not committed (site/data/split/ is in
.gitignore). The page falls back to the full files when the split ones are missing.

    python scripts/split_apac_data.py
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "site", "data")
OUT = os.path.join(DATA, "split")


def dump(name, obj):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def prices():
    path = os.path.join(DATA, "apac_prices.json")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        ds = json.load(f)
    years = sorted({d[:4] for d in ds.get("days", {})})
    meta = {k: v for k, v in ds.items() if k not in ("days", "status", "extra", "fx")}
    meta["years"] = years
    # the ECB rates of the last days before each year, so a year loaded alone still has a rate for its first days
    fx = ds.get("fx", {})
    for y in years:
        part = {}
        for k in ("days", "status", "extra"):
            part[k] = {d: v for d, v in (ds.get(k) or {}).items() if d[:4] == y}
        before = sorted(d for d in fx if d < y + "-01-01")[-10:]
        part["fx"] = {d: v for d, v in fx.items() if d[:4] == y or d in before}
        dump(f"apac-prices-{y}.json", part)
    dump("apac-prices-meta.json", meta)
    print(f"prices: {len(years)} years ({years[0]} to {years[-1]})")


def gen():
    path = os.path.join(DATA, "apac_gen.json")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        ds = json.load(f)
    index = {k: v for k, v in ds.items() if k != "areas"}
    index["areas"] = {}
    for k, a in ds.get("areas", {}).items():
        if not re.fullmatch(r"[A-Za-z0-9-]+", k):
            continue
        index["areas"][k] = dict({kk: vv for kk, vv in a.items() if kk != "days"}, n=len(a.get("days") or {}))
        dump(f"apac-gen-{k}.json", {"days": a.get("days") or {}})
    dump("apac-gen-index.json", index)
    print(f"generation: {len(index['areas'])} areas")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    prices()
    gen()

"""Fuel and CO2 prices for the Spotrank merit-order chart.

Each price has its own file, with the manual history and then the automatic values from the daily job:
  - TTF: data/ttf_prices.csv (scripts/ttf_store.py, filled by scripts/fetch_ttf.py from EEX)
  - EUA: data/eua_prices.csv (scripts/eua_store.py, filled by scripts/fetch_eua.py from EEX's auctions)
  - Coal: data/coal_prices.csv (scripts/coal_store.py, filled by scripts/fetch_coal.py from ICE API2 futures)
New exports are merged into all three (an uploaded value always wins over an automatic one), and the site
file site/data/fuel_prices.json is rebuilt from them.

    python scripts/build_fuel_prices.py --merge Fuel_and_Carbon_export.xlsx
    python scripts/build_fuel_prices.py            # rebuild the site file only

The export is the "Data Hub" layout: side-by-side blocks of Date | Value | Unit,
each under a "Market name" header (TTF spot, Coal ARA CIF Spot EUR/tonne,
CO2 EUA spot). Values from the new file replace existing ones on the same date;
the script lists every changed value so revisions are visible.

Running-cost assumptions for the chart are set in ASSUMPTIONS below and are
copied into the site file, so the page and this script always agree.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys

import coal_store
import eua_store
import ttf_store

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV_PATH = os.path.join(ROOT, "data", "fuel_prices.csv")
OUT_PATH = os.path.join(ROOT, "site", "data", "fuel_prices.json")
SERIES = {   # key -> (words that identify the market name, expected unit)
    "ttf": (("ttf",), "EUR/MWh"),
    "eua": (("eua", "co2"), "EUR/tonne"),
    "coal": (("coal",), "EUR/tonne"),
}
LABELS = {"ttf": "TTF spot", "eua": "CO2 EUA spot", "coal": "Coal ARA CIF spot"}
CSV_KEYS = ()   # every price now has its own file (TTF, EUA, coal); data/fuel_prices.csv is no longer used
# one letter per (product, source) for the site's per-day TTF source string
TTF_CODES = {("day-ahead", "eex"): "d", ("weekend", "eex"): "w", ("holiday", "eex"): "h",
             ("day-ahead", "manual"): "D", ("weekend", "manual"): "W", ("holiday", "manual"): "H",
             ("front-month", "yahoo"): "f"}
# one letter per EUA day: manual spot, an EEX auction on that day, or the last auction carried forward
EUA_LABELS = {"M": "EUA spot (manual upload)", "a": "EUA auction, EEX", "c": "EUA auction, EEX (carried forward)"}
COAL_LABELS = {"M": "Coal CIF ARA (manual upload)", "a": "API2 futures, ICE", "c": "API2 futures, ICE (carried forward)"}

# Running cost (short-run marginal cost) = fuel / efficiency + CO2 x emission factor / efficiency + variable O&M.
# Emission factors: IPCC 2006 defaults, t CO2 per MWh of fuel. Fixed costs in EUR/MWh of electricity.
ASSUMPTIONS = {
    "gas_ccgt": {"eff": 0.56, "ef": 0.202, "vom": 3},
    "gas_ocgt": {"eff": 0.37, "ef": 0.202, "vom": 5},
    "coal": {"eff": 0.40, "ef": 0.341, "vom": 4, "mwh_per_t": 6.978},
    "lignite": {"eff": 0.36, "ef": 0.364, "vom": 4, "fuel": 6},
    "oil": {"eff": 0.38, "ef": 0.279, "vom": 5, "fuel": 45},
    "fixed": {"solar": 0, "wind": 0, "hydro_ror": 0, "nuclear": 10, "biomass": 35, "other": 50},
}


def read_csv():
    data = {}
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                data[row["date"]] = {k: (float(row[k]) if row.get(k) not in (None, "") else None) for k in CSV_KEYS}
    return data


def write_csv(data):
    if not CSV_KEYS:
        return
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", *CSV_KEYS])
        for d in sorted(data):
            if all(data[d].get(k) is None for k in CSV_KEYS):
                continue
            w.writerow([d, *["" if data[d].get(k) is None else f"{data[d][k]:.4f}".rstrip("0").rstrip(".") for k in CSV_KEYS]])


def read_export(path):
    """{key: {date: value}} from a Data Hub export (first sheet that has the blocks)."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    found, notes = {}, []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        head = rows[0]
        for c, cell in enumerate(head):
            if str(cell).strip().lower() != "market name" or c + 1 >= len(head):
                continue
            name = str(head[c + 1] or "").lower()
            key = next((k for k, (words, _) in SERIES.items() if any(w in name for w in words)), None)
            if key is None or key in found:
                continue
            vals, units = {}, set()
            for r in rows[2:]:
                d, v = r[c] if c < len(r) else None, r[c + 1] if c + 1 < len(r) else None
                u = r[c + 2] if c + 2 < len(r) else None
                if d is None or v is None or not isinstance(v, (int, float)):
                    continue
                day = d.date() if isinstance(d, dt.datetime) else d if isinstance(d, dt.date) else None
                if day is None:
                    continue
                vals[day.isoformat()] = float(v)
                if u:
                    units.add(str(u).strip())
            bad = units - {SERIES[key][1]}
            if bad:
                notes.append(f"{LABELS[key]}: unexpected unit {sorted(bad)} (expected {SERIES[key][1]})")
            found[key] = vals
        if found:
            break
    missing = [LABELS[k] for k in SERIES if k not in found]
    if missing:
        notes.append("not found in the file: " + ", ".join(missing))
    return found, notes


def merge(data, found, ttf, eua, coal):
    added, changed = {k: 0 for k in SERIES}, []
    for k, vals in found.items():
        if k in ("ttf", "eua", "coal"):   # uploaded values replace automatic ones on the same date
            store, rows = {"ttf": (ttf_store, ttf), "eua": (eua_store, eua), "coal": (coal_store, coal)}[k]
            n, ch = store.merge_manual(rows, vals)
            added[k] += n
            changed += [(d, LABELS[k] + ("" if src == "manual" else f" (was {src})"), old, new) for d, old, new, src in ch]
            continue
        for d, v in vals.items():
            row = data.setdefault(d, {kk: None for kk in CSV_KEYS})
            old = row[k]
            if old is None:
                added[k] += 1
            elif abs(old - v) > 1e-6:
                changed.append((d, LABELS[k], old, v))
            row[k] = v
    return added, changed


def eua_code(r):
    if r["source"] == "manual":
        return "M"
    return "c" if r.get("carried_forward") == "yes" else "a"


def coal_code(r):
    if r["source"] == "manual":
        return "M"
    return "c" if "carried_forward" in (r.get("flags") or "") else "a"


def write_site(data, ttf=None, eua=None, coal=None):
    ttf = ttf_store.read() if ttf is None else ttf
    eua = eua_store.visible(eua_store.read() if eua is None else eua)   # EEX values only once the switch is on
    coal = coal_store.read() if coal is None else coal

    def val(d, k):
        if k == "ttf":
            return ttf[d]["price_eur_mwh"] if d in ttf else None
        if k == "eua":
            return eua[d]["price_eur_t"] if d in eua else None
        if k == "coal":
            return coal[d]["price_eur_t"] if d in coal else None
        return data.get(d, {}).get(k)
    days = sorted(set(d for d in data if any(data[d].get(k) is not None for k in CSV_KEYS)) | set(ttf) | set(eua) | set(coal))
    if not days:
        sys.exit("No fuel prices to write.")
    first, last = dt.date.fromisoformat(days[0]), dt.date.fromisoformat(days[-1])
    full = [(first + dt.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    series = {k: [None if val(d, k) is None else round(val(d, k), 3) for d in full] for k in SERIES}
    latest = {k: max((d for d in days if val(d, k) is not None), default=None) for k in SERIES}
    src = "".join(TTF_CODES.get((ttf[d]["product"], ttf[d]["source"]), "?") if d in ttf else "-" for d in full)
    eua_src = "".join(eua_code(eua[d]) if d in eua else "-" for d in full)
    coal_src = "".join(coal_code(coal[d]) if d in coal else "-" for d in full)
    out = {
        "meta": {
            "series": {k: {"name": LABELS[k], "unit": SERIES[k][1].replace("EUR/tonne", "EUR/t")} for k in SERIES},
            "latest": latest,
            "ttf_sources": {c: ttf_store.LABELS.get(ps, f"TTF {ps[0]}, {ps[1]}") for ps, c in TTF_CODES.items()},
            "ttf_dates": "Weekdays: the day-ahead price on its trade date (for the next gas day); weekends: the weekend contract.",
            "eua_sources": EUA_LABELS,
            "coal_sources": COAL_LABELS,
            "assumptions": ASSUMPTIONS,
            "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        },
        "start": full[0],
        **series,
        "ttf_src": src,
        "eua_src": eua_src,
        "eua_auction": {d: {"date": r["auction_date"], "auction": r["auction"]} for d, r in eua.items() if r["source"] == "eex"},
        "coal_src": coal_src,
        "coal_info": {d: {"contract": r["contract"], "trade_date": r["trade_date"], "flags": r.get("flags") or "", "usd": r.get("price_usd_t") or ""}
                      for d, r in coal.items() if r["source"] != "manual"},
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    return latest, len(full)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--merge", nargs="*", default=[], help="Data Hub export(s) (.xlsx) to merge in")
    args = ap.parse_args()
    data, ttf, eua, coal = read_csv(), ttf_store.read(), eua_store.read(), coal_store.read()
    for path in args.merge:
        found, notes = read_export(path)
        added, changed = merge(data, found, ttf, eua, coal)
        print(f"{os.path.basename(path)}: " + ", ".join(f"{LABELS[k]} {len(found.get(k, {}))} days ({added[k]} new)" for k in SERIES))
        for n in notes:
            print("  note:", n)
        if changed:
            print(f"  {len(changed)} values changed from what was stored:")
            for d, name, old, new in changed[:40]:
                print(f"    {d} {name}: {old:g} -> {new:g}")
            if len(changed) > 40:
                print(f"    ... and {len(changed) - 40} more")
    if args.merge:
        write_csv(data)
        ttf_store.write(ttf)
        eua_store.write(eua)
        coal_store.write(coal)
    latest, n = write_site(data, ttf, eua, coal)
    print(f"wrote {OUT_PATH}: {n} days; latest " + ", ".join(f"{LABELS[k]} {latest[k]}" for k in SERIES))


if __name__ == "__main__":
    main()

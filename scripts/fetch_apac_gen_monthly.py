"""Monthly gas, coal and total generation further back than the daily data, for the Gas vs coal chart of the
Asia-Pacific Generation tab.

    python scripts/fetch_apac_gen_monthly.py --areas JP              # daily run: Japan's last two fiscal years
    python scripts/fetch_apac_gen_monthly.py --areas JP,NZ,NEM,WA --from 2016-01
    python scripts/fetch_apac_gen_monthly.py --merge /tmp/apac_genm_new.json

Writes site/data/apac_gen_monthly.json:
    {"areas": {key: {"name", "gas", "source", "url", "note", "months": {"YYYY-MM": [gas MWh, coal MWh, all MWh]}}}}
"all" is every source's generation, the denominator of the shares. Months already stored stay unless fetched again.

Sources:
  - JP: METI, 電力調査統計 2-(1) 発電実績 (monthly, one Excel file per fiscal year, from April 2016): generation of
    the licensed electricity companies, in 1,000 kWh (= MWh), summed over companies (the 合計 row). Coal = 火力 石炭,
    LNG = 火力 ＬＮＧ, all = 計. Before April 2016 the statistics covered only the old utilities, so they are not used.
  - NZ: the Electricity Authority's Generation_MD files, with the daily file's fuel mapping (fetch_apac_gen.fetch_nz).
  - NEM and its regions: AEMO's MMSDM monthly archive. DISPATCH_UNIT_SCADA (5-minute MW, positive values) by DUID;
    fuel from GENUNITS.CO2E_ENERGY_SOURCE through DUALLOC; region and dispatch type from DUDETAILSUMMARY (loads left
    out); rooftop solar from ROOFTOP_PV_ACTUAL (measurement, else satellite) where the month's archive has it.
  - WA: AEMO WA's facility-scada files (30-minute MWh by facility, the format before the October 2023 reform), fuel
    from fetch_apac_gen.WA_FUEL; rooftop solar from the yearly distributed-pv file where there is one.
Areas with a daily history stop the month before it starts, so the page can join the two.
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch_apac_gen as G   # noqa: E402

OUT = os.path.join(HERE, "..", "site", "data", "apac_gen_monthly.json")
METI = "https://www.enecho.meti.go.jp/statistics/electric_power/ep002/"
MMSDM = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/"
NOTES = []

META = {
    "JP": {"name": "Japan", "gas": "LNG",
           "source": "METI, 電力調査統計 2-(1) 発電実績 (monthly generation of the licensed electricity companies, all of Japan)",
           "url": METI + "results.html",
           "note": "METI's statistics count the generation of licensed electricity companies, Okinawa and Hokkaido included; "
                   "the grid companies' area data, used after METI's latest month, count what each area's plants supplied. "
                   "The shares are close but the two can step at the join."},
    "NZ": {"name": "New Zealand", "gas": "Gas", "source": "Electricity Authority, generation output by plant (Generation_MD), CC BY 4.0",
           "url": "https://www.emi.ea.govt.nz/Wholesale/Datasets/Generation/Generation_MD", "note": ""},
    "WA": {"name": "Western Australia", "gas": "Gas",
           "source": "AEMO WA: facility output (facility-scada, before the October 2023 reform) by fuel from a hand-made facility table; rooftop solar estimate (distributed-pv)",
           "url": "https://data.wa.aemo.com.au/public/public-data/datafiles/facility-scada/", "note": ""},
}
for _k, _n in [("NEM", "NEM"), ("NEM-NSW", "New South Wales"), ("NEM-QLD", "Queensland"), ("NEM-VIC", "Victoria"),
               ("NEM-SA", "South Australia"), ("NEM-TAS", "Tasmania")]:
    META[_k] = {"name": _n, "gas": "Gas",
                "source": "AEMO MMSDM archive: unit output (DISPATCH_UNIT_SCADA) by fuel (GENUNITS energy source) and region (DUDETAILSUMMARY); rooftop solar (ROOFTOP_PV_ACTUAL)",
                "url": MMSDM, "note": "Coal: black and brown coal together."}


def note(s):
    print(s, flush=True)
    NOTES.append(s)


def ym(y, m):
    return f"{y}-{m:02d}"


def month_iter(a, b):
    """(y, m) from 'YYYY-MM' a to b inclusive."""
    y, m = int(a[:4]), int(a[5:7])
    while ym(y, m) <= b:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def nfkc(s):
    return unicodedata.normalize("NFKC", str(s or "")).replace(" ", "").replace("　", "")


# ---------------------------------------------------------------- Japan (METI)
def meti_file(fy):
    if fy == 2016:
        return f"xls/2016/2-1-H28.xlsx"
    if fy == 2017:
        return f"xls/2017/2-1-H29.xlsx"
    return f"xls/{fy}/2-1-{fy}.xlsx"


def fetch_jp(first, last):
    import openpyxl
    out = {}
    fy0 = int(first[:4]) - (1 if int(first[5:7]) < 4 else 0)
    fy1 = int(last[:4]) - (1 if int(last[5:7]) < 4 else 0)
    fy0 = max(fy0, 2016)
    for fy in range(fy0, fy1 + 1):
        url = METI + meti_file(fy)
        raw = None
        for attempt in range(3):
            try:
                raw = G.get(url, headers={"Referer": METI + "results.html"}, timeout=180)
            except urllib.error.HTTPError as e:
                note(f"JP: FY{fy}: {e} ({url})")
                raw = None
                break
            if raw[:2] == b"PK":
                break
            note(f"JP: FY{fy}: not an Excel file ({len(raw)} bytes, starts {raw[:40]!r}); retrying")
            raw = None
            time.sleep(20)
        if raw is None:
            continue
        try:
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        except Exception as e:  # noqa
            note(f"JP: FY{fy}: unreadable ({type(e).__name__})")
            continue
        got = 0
        for sn in wb.sheetnames:
            m = re.fullmatch(r"(\d{4})\.(\d{1,2})", sn.strip())
            if not m:
                continue
            k = ym(int(m.group(1)), int(m.group(2)))
            if not (first <= k <= last):
                continue
            rows = list(wb[sn].iter_rows(values_only=True))
            hi = next((i for i, r in enumerate(rows[:10]) if r and nfkc(r[0]) == "事業者名"), None)
            if hi is None:
                note(f"JP: {sn}: no header row")
                continue
            grp, cur = [], ""
            for c in rows[hi]:
                cur = nfkc(c) or cur
                grp.append(cur)
            sub = [nfkc(c) for c in rows[hi + 1]]
            col = {}
            for j, (g, s_) in enumerate(zip(grp, sub)):
                if g.startswith("火力") and s_ == "石炭":
                    col["coal"] = j
                elif g.startswith("火力") and s_ == "LNG":
                    col["lng"] = j
                elif g == "計" and not s_:
                    col["all"] = j
            if len(col) < 3:
                note(f"JP: {sn}: columns found {col}; skipped")
                continue
            num = lambda v: float(v) if isinstance(v, (int, float)) else None   # noqa: E731
            ti = next((i for i, r in enumerate(rows) if r and nfkc(r[0]) == "合計"), None)
            tot = rows[ti] if ti is not None else None
            vals = [num(tot[col[k]]) if tot is not None and col[k] < len(tot) else None for k in ("lng", "coal", "all")]
            if None in vals or vals[2] <= 0:
                # no stored total (formulas without saved values): add up the companies instead
                body = rows[hi + 2: ti if ti is not None else len(rows)]
                vals = [sum(num(r[col[k]]) or 0 for r in body if r and len(r) > col[k] and r[0] and not nfkc(r[0]).startswith("備考") and not nfkc(r[0]).endswith("計")) for k in ("lng", "coal", "all")]
                if fy == fy0 or sn.endswith(".4"):
                    note(f"JP: {sn}: no stored total row values; summed {len(body)} company rows")
            g_, c_, a_ = vals
            if a_ <= 0:
                note(f"JP: {sn}: no values; skipped")
                continue
            out[k] = [round(g_), round(c_), round(a_)]
            got += 1
        note(f"JP: FY{fy}: {got} month(s)")
        time.sleep(1)
    return {"JP": out}


# ---------------------------------------------------------------- New Zealand
def fetch_nz(first, last):
    y1, m1 = int(last[:4]), int(last[5:7])
    end = (date(y1 + (m1 == 12), m1 % 12 + 1, 1) - timedelta(days=1))
    days = G.fetch_nz(date(int(first[:4]), int(first[5:7]), 1), end)
    acc = defaultdict(lambda: [0.0, 0.0, 0.0, set()])
    for d, fu in days.items():
        a = acc[d[:7]]
        a[0] += fu.get("Gas", 0)
        a[1] += fu.get("Coal", 0)
        a[2] += sum(fu.values())
        a[3].add(d)
    out = {}
    for k, (g_, c_, t, ds) in acc.items():
        y, m = int(k[:4]), int(k[5:7])
        n = (date(y + (m == 12), m % 12 + 1, 1) - date(y, m, 1)).days
        if len(ds) < n:
            note(f"NZ: {k}: {len(ds)} of {n} days; skipped")
            continue
        out[k] = [round(g_), round(c_), round(t)]
    note(f"NZ: {len(out)} month(s)")
    return {"NZ": out}


# ---------------------------------------------------------------- NEM (MMSDM)
def mmsdm_rows(zb, table):
    """Rows of an MMSDM CSV with its I (header) line as {column: index}; streams the zip member."""
    z = zipfile.ZipFile(io.BytesIO(zb))
    for n in z.namelist():
        with z.open(n) as fh:
            if n.lower().endswith(".zip"):
                yield from mmsdm_rows(fh.read(), table)
                continue
            hdr = None
            for c in csv.reader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace", newline="")):
                if not c:
                    continue
                if c[0] == "I":
                    hdr = {h: i for i, h in enumerate(c)} if len(c) > 2 and c[2] == table else None
                elif c[0] == "D" and hdr:
                    yield hdr, c


def mmsdm_listing(y, m):
    url = f"{MMSDM}{y}/MMSDM_{y}_{m:02d}/MMSDM_Historical_Data_SQLLoader/DATA/"
    t = G.get(url, timeout=120).decode("utf-8", "replace")
    return {n.rsplit("/", 1)[-1]: (n if n.startswith("http") else "https://nemweb.com.au" + n)
            for n in re.findall(r'href="([^"]+\.zip)"', t, re.I)}


def fetch_nem(first, last):
    out = defaultdict(dict)
    fuel_of, reg_of = {}, {}
    for y, m in month_iter(first, last):
        k = ym(y, m)
        try:
            files = mmsdm_listing(y, m)
        except Exception as e:  # noqa
            note(f"NEM: {k}: no archive listing ({e})")
            continue
        pick = lambda key: next((u for n, u in files.items() if re.search(key, n, re.I)), None)   # noqa: E731
        # reference tables: energy source per generating set, DUID to set, region and type per DUID
        try:
            gen_src = {}
            for h, c in mmsdm_rows(G.get(pick(r"_GENUNITS_\d"), timeout=120), "GENUNITS"):
                gen_src[c[h["GENSETID"]].strip('"')] = c[h["CO2E_ENERGY_SOURCE"]].strip('"') if "CO2E_ENERGY_SOURCE" in h else ""
            for h, c in mmsdm_rows(G.get(pick(r"_DUALLOC_\d"), timeout=120), "DUALLOC"):
                src = gen_src.get(c[h["GENSETID"]].strip('"'))
                if src:
                    fuel_of[c[h["DUID"]].strip('"')] = src
            for h, c in mmsdm_rows(G.get(pick(r"_DUDETAILSUMMARY_\d"), timeout=120), "DUDETAILSUMMARY"):
                reg_of[c[h["DUID"]].strip('"')] = (c[h["REGIONID"]].strip('"'), c[h["DISPATCHTYPE"]].strip('"'))
        except Exception as e:  # noqa
            note(f"NEM: {k}: reference tables: {type(e).__name__} {e}")
        su = pick(r"DISPATCH_UNIT_SCADA_\d")
        if not su:
            note(f"NEM: {k}: no DISPATCH_UNIT_SCADA file")
            continue
        acc = defaultdict(lambda: [0.0, 0.0, 0.0])
        unknown = defaultdict(float)
        n_int = set()
        for h, c in mmsdm_rows(G.get(su, timeout=600), "UNIT_SCADA"):
            try:
                mw = float(c[h["SCADAVALUE"]])
            except (ValueError, KeyError):
                continue
            if mw <= 0:
                continue
            t = datetime.strptime(c[h["SETTLEMENTDATE"]].strip('"'), "%Y/%m/%d %H:%M:%S") - timedelta(minutes=5)
            if ym(t.year, t.month) != k:
                continue
            n_int.add(t)
            duid = c[h["DUID"]].strip('"')
            reg, kind = reg_of.get(duid, (None, ""))
            area = G.NEM_REGIONS.get(reg)
            if not area or kind.upper() == "LOAD":
                unknown[duid] += mw / 12
                continue
            fu = G.nem_fuel_of("", fuel_of.get(duid, ""), "")
            a = acc[area]
            if fu == "Gas":
                a[0] += mw / 12
            elif fu in ("Black coal", "Brown coal"):
                a[1] += mw / 12
            a[2] += mw / 12
        roof_ok = False
        ru = pick(r"ROOFTOP_PV_ACTUAL_\d")
        if ru:
            roof = defaultdict(dict)
            for h, c in mmsdm_rows(G.get(ru, timeout=300), "ACTUAL"):
                try:
                    reg, ts, typ, p = c[h["REGIONID"]].strip('"'), c[h["INTERVAL_DATETIME"]].strip('"'), c[h["TYPE"]].strip('"'), float(c[h["POWER"]] or 0)
                except (KeyError, ValueError):
                    continue
                if reg in G.NEM_REGIONS:
                    roof[(G.NEM_REGIONS[reg], ts)][typ] = p
            for (area, ts), v in roof.items():
                p = v.get("MEASUREMENT", v.get("SATELLITE"))
                t = datetime.strptime(ts, "%Y/%m/%d %H:%M:%S") - timedelta(minutes=30)
                if p and p > 0 and ym(t.year, t.month) == k and area in acc:
                    acc[area][2] += p / 2
                    roof_ok = True
        days_in = (date(y + (m == 12), m % 12 + 1, 1) - date(y, m, 1)).days
        if len(n_int) < days_in * 288 * 0.98:
            note(f"NEM: {k}: only {len(n_int)} of {days_in * 288} intervals; skipped")
            continue
        for area, (g_, c_, t) in acc.items():
            out[area][k] = [round(g_), round(c_), round(t)]
        tot = [sum(acc[a][i] for a in acc) for i in range(3)]
        out["NEM"][k] = [round(v) for v in tot]
        if unknown:
            top = sorted(unknown.items(), key=lambda kv: -kv[1])[:5]
            if sum(unknown.values()) > 0.005 * tot[2]:
                note(f"NEM: {k}: {sum(unknown.values()):,.0f} MWh from units without a region or that are loads: "
                     + ", ".join(f"{d} {v:,.0f}" for d, v in top))
        if not roof_ok:
            note(f"NEM: {k}: no rooftop solar in the archive; all generation leaves it out")
        print(f"NEM {k}: gas {tot[0] / tot[2]:.1%}, coal {tot[1] / tot[2]:.1%}", flush=True)
        time.sleep(0.5)
    return dict(out)


# ---------------------------------------------------------------- Western Australia (before the reform)
def fetch_wa(first, last):
    out = {}
    unknown = defaultdict(float)
    dpv = {}
    for y, m in month_iter(first, last):
        k = ym(y, m)
        try:
            raw = G.get(f"{G.WA_DATA}facility-scada/facility-scada-{y}-{m:02d}.csv", timeout=300)
        except urllib.error.HTTPError as e:
            note(f"WA: {k}: {e}")
            continue
        rd = csv.reader(io.StringIO(raw.decode("utf-8", "replace")))
        hdr = next(rd)
        ix = {h.strip(): i for i, h in enumerate(hdr)}
        g_ = c_ = t = 0.0
        for r in rd:
            try:
                ti = datetime.strptime(r[ix["Trading Interval"]].strip('"'), "%Y-%m-%d %H:%M:%S")
                mwh = float(r[ix["Energy Generated (MWh)"]] or 0)
            except (KeyError, ValueError, IndexError):
                continue
            if mwh <= 0 or ym(ti.year, ti.month) != k:
                continue
            code = r[ix["Facility Code"]].strip('"')
            fu = G.wa_fuel_of(code)
            if fu == "Other":
                unknown[code] += mwh
            if fu == "Gas":
                g_ += mwh
            elif fu == "Coal":
                c_ += mwh
            t += mwh
        # rooftop solar: the yearly estimate file (5-minute MW), where there is one
        if y not in dpv:
            per = defaultdict(float)
            try:
                pts = []
                for r_ in G.wa_rows(G.get(f"{G.WA_DATA}estimated-dpv-csv/distributed-pv-new-{y}.csv", timeout=300)):
                    tt = G.wa_time(r_[0]) if r_ else None
                    if tt is None or len(r_) < 2:
                        continue
                    try:
                        pts.append((tt, max(0.0, float(r_[1]))))
                    except ValueError:
                        continue
                step = min((b[0] - a_[0]).total_seconds() for a_, b in zip(pts[:50], pts[1:51]) if b[0] > a_[0]) / 3600 if len(pts) > 2 else 1 / 12
                for tt, mw in pts:
                    per[ym(tt.year, tt.month)] += mw * step
            except Exception as e:  # noqa
                note(f"WA: rooftop solar {y}: {type(e).__name__} {str(e)[:80]}")
            dpv[y] = per
        roof = dpv[y].get(k, 0.0)
        if not roof:
            note(f"WA: {k}: no rooftop solar estimate; all generation leaves it out")
        out[k] = [round(g_), round(c_), round(t + roof)]
        print(f"WA {k}: gas {g_ / (t + roof):.1%}, coal {c_ / (t + roof):.1%}", flush=True)
        time.sleep(0.5)
    if unknown:
        top = sorted(unknown.items(), key=lambda kv: -kv[1])[:15]
        note("WA: facilities counted as Other (add them to WA_FUEL if they burn gas or coal): "
             + ", ".join(f"{c} {v:,.0f} MWh" for c, v in top))
    return {"WA": out}


# ---------------------------------------------------------------- main
def load(path=OUT):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"areas": {}}


def save(ds):
    ds["about"] = ("Monthly gas, coal and all generation (MWh) for the Gas vs coal chart, further back than the daily "
                   "generation data; written by scripts/fetch_apac_gen_monthly.py.")
    ds["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for k, a in ds["areas"].items():
        a.update({kk: vv for kk, vv in META.get(k.split("-")[0] if k not in META else k, {}).items() if kk != "name"})
        a["name"] = META.get(k, {}).get("name", a.get("name", k))
        a["months"] = dict(sorted(a.get("months", {}).items()))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(ds, f, ensure_ascii=False, separators=(",", ":"))


def first_daily_month(area):
    """The first month the daily file covers for this area (its monthly history stops the month before)."""
    try:
        gen = G.load()
    except Exception:  # noqa
        return None
    days = sorted(gen.get(area, {}))
    return days[0][:7] if days else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--areas", default="JP")
    ap.add_argument("--from", dest="frm", default=None, help="first month, YYYY-MM (default: JP the last two fiscal years; others 2016-01)")
    ap.add_argument("--merge", default=None, help="overlay the areas and months of this file onto the current one")
    a = ap.parse_args()
    ds = load()
    if a.merge:
        new = load(a.merge)
        for k, v in new.get("areas", {}).items():
            cur = ds["areas"].setdefault(k, {"months": {}})
            cur.setdefault("months", {}).update(v.get("months", {}))
        save(ds)
        print(f"merged {len(new.get('areas', {}))} area(s)")
        return
    today = datetime.now(timezone.utc).date()
    last_full = ym((today.replace(day=1) - timedelta(days=1)).year, (today.replace(day=1) - timedelta(days=1)).month)
    for area in [x.strip() for x in a.areas.split(",") if x.strip()]:
        if area == "JP":
            fy = today.year - (1 if today.month < 4 else 0)
            first = a.frm or ym(fy - 1, 4)
            try:
                got = fetch_jp(max(first, "2016-04"), ym(today.year, today.month))
            except Exception as e:  # noqa
                note(f"JP failed: {type(e).__name__}: {str(e)[:150]}")
                continue
        else:
            first = a.frm or "2016-01"
            fd = first_daily_month("NEM-NSW" if area == "NEM" else area)
            last = last_full
            if fd:
                y, m = int(fd[:4]), int(fd[5:7])
                last = min(last, ym(y - (m == 1), 12 if m == 1 else m - 1))
            if first > last:
                note(f"{area}: nothing to fetch ({first} to {last})")
                continue
            note(f"{area}: {first} to {last}")
            got = {}
            for y in range(int(first[:4]), int(last[:4]) + 1):   # a year at a time, so one failure loses one year at most
                a_, b_ = max(first, f"{y}-01"), min(last, f"{y}-12")
                try:
                    part = {"NZ": fetch_nz, "NEM": fetch_nem, "WA": fetch_wa}[area](a_, b_)
                except Exception as e:  # noqa
                    note(f"{area}: {a_} to {b_} failed: {type(e).__name__}: {str(e)[:150]}")
                    continue
                for k, months in part.items():
                    got.setdefault(k, {}).update(months)
                    ds["areas"].setdefault(k, {"months": {}}).setdefault("months", {}).update(months)
                save(ds)
        for k, months in got.items():
            ds["areas"].setdefault(k, {"months": {}}).setdefault("months", {}).update(months)
        save(ds)   # after each area, so a later failure keeps what came before
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### Monthly gas and coal generation\n\n" + "\n".join(f"- {n}" for n in NOTES) + "\n")


if __name__ == "__main__":
    main()

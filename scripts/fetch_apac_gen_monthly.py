"""Monthly gas, coal and total generation further back than the daily data, for the Gas vs coal chart of the
Asia-Pacific Generation tab.

    python scripts/fetch_apac_gen_monthly.py --areas JP              # daily run: Japan's last two fiscal years
    python scripts/fetch_apac_gen_monthly.py --areas JP,NZ,NEM,WA --from 2016-01
    python scripts/fetch_apac_gen_monthly.py --merge /tmp/apac_genm_new.json

Writes site/data/apac_gen_monthly.json:
    {"areas": {key: {"name", "gas", "source", "url", "note", "months": {"YYYY-MM": [gas MWh, coal MWh, all MWh]},
                     optional "fuels": [names], "mix": {"YYYY-MM": [MWh per fuel]}}}}
Areas with "mix" (South Korea, India, China) have no daily data: the Generation tab draws their whole mix by month.
"all" is every source's generation, the denominator of the shares. Months already stored stay unless fetched again.

Sources:
  - JP: METI, 電力調査統計 2-(1) 発電実績 (monthly, one Excel file per fiscal year, from April 2016): generation of
    the licensed electricity companies, in 1,000 kWh (= MWh), summed over companies (the 合計 row). Coal = 火力 石炭,
    LNG = 火力 ＬＮＧ, all = 計. Before April 2016 the statistics covered only the old utilities, so they are not used.
  - NZ: the Electricity Authority's Generation_MD files, with the daily file's fuel mapping (fetch_apac_gen.fetch_nz).
  - NEM and its regions: AEMO's MMSDM monthly archive. DISPATCH_UNIT_SCADA (5-minute MW, positive values) by DUID;
    fuel from GENUNITS.CO2E_ENERGY_SOURCE through DUALLOC; region and dispatch type from DUDETAILSUMMARY (loads left
    out); rooftop solar from ROOFTOP_PV_ACTUAL (measurement, else satellite) where the month's archive has it.
  - KR: KPX, EPSIS 전력거래량(전력시장·PPA) 연료원별 (monthly, GWh, from January 2002): the electricity traded in the market
    by fuel, at the busbar (net of the plants' own use), plus plants on power purchase agreements outside the market
    (PPA, mostly small solar). Coal = 유연탄 + 무연탄 + 석탄가스화 (IGCC); Other RES = 연료전지 + 해양 + 폐기물;
    Other non-RES = 기타. Not included: plants that sell straight to KEPCO outside both, and captive plants.
  - IN: two CEA reports joined. Coal, lignite, gas, oil, nuclear and (large) hydro: the daily generation report's
    subreport 17 (Category Wise- Fuel Wise Generation, npp.gov.in) of the month's last day, column "During the current
    month, Actual (MU)" (= GWh); plants of 25 MW and more that CEA monitors, captive plants not included, Bhutan's
    imports left out. Wind, solar, biomass, bagasse, small hydro and other renewables: CEA's Monthly Renewable Energy
    Generation report (cea.nic.in reports dashboard), the all-India table; a month without its own report takes the
    "same month last year" column of the next year's. A month is stored only when both are in. From April 2018.
  - CN: NBS, "Industrial Production Operation in <month>" (English press releases, stats.gov.cn), the table Output of
    Major Industrial Products: thermal, hydro, nuclear, wind and solar power of industrial enterprises above the
    designated size, in 100 million kWh. Thermal is not split into coal and gas, so China has no Gas vs coal chart;
    distributed solar is mostly missing. January and February come as one figure, split here by days.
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
import urllib.parse
import urllib.request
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
           "note": "METI's statistics count the generation of licensed electricity companies at the generator, Okinawa and "
                   "Hokkaido included; the page draws them next to the grid companies' area data where the two overlap."},
    "NZ": {"name": "New Zealand", "gas": "Gas", "source": "Electricity Authority, generation output by plant (Generation_MD), CC BY 4.0",
           "url": "https://www.emi.ea.govt.nz/Wholesale/Datasets/Generation/Generation_MD", "note": ""},
    "KR": {"name": "South Korea", "gas": "LNG",
           "source": "KPX, EPSIS: electricity traded by fuel (전력거래량, market and PPA), monthly",
           "url": "https://epsis.kpx.or.kr/epsisnew/selectEkmaPtdBftChart.do?menuId=040501",
           "note": "Electricity traded in KPX's market by fuel, at the busbar, plus plants on power purchase agreements outside it "
                   "(PPA, mostly small solar, not split by fuel). Fuel cells, waste and ocean are under Other RES, as Korea counts them "
                   "as new and renewable energy; IGCC is under coal. Plants selling straight to KEPCO and captive plants are not in it. "
                   "KPX publishes each month about six weeks after it ends."},
    "IN": {"name": "India", "gas": "Gas",
           "source": "CEA: daily generation report, subreport 17 (fuel-wise, month to date)",
           "url": "https://npp.gov.in/publishedReports",
           "source2": "CEA: Monthly Renewable Energy Generation report",
           "url2": "https://cea.nic.in/reports/dashboardView?headingId=107&subHeadingId=1003&subSubHeadingId=10068&lang=en",
           "note": "Coal, lignite, gas, oil, nuclear and hydro are the plants of 25 MW and more that CEA monitors (captive plants are "
                   "not in it); wind, solar, biomass, bagasse, small hydro and other renewables come from CEA's monthly "
                   "renewable report. Imports from Bhutan are left out. Gas includes naphtha; oil is diesel. CEA publishes "
                   "the renewable report about six weeks after the month, so the latest months come later. March to May 2020 have no "
                   "daily reports: thermal, nuclear and hydro come from CEA's monthly executive summary, with thermal split "
                   "into coal, lignite, gas and oil by the fuel shares of the daily reports around the gap (an estimate). "
                   "November 2018's renewables come from the December 2018 report's fiscal-year table."},
    "CN": {"name": "China", "gas": "Gas",
           "source": "National Bureau of Statistics, Industrial Production Operation (monthly press release, output of major industrial products)",
           "url": "https://www.stats.gov.cn/english/PressRelease/",
           "note": "Generation of industrial enterprises above the designated size, so most distributed (rooftop) solar is "
                   "missing. Thermal is coal and gas together (and a little biomass and waste): the statistics don't split it. "
                   "January and February are published as one figure; they are split here by the number of days.",
           "gc_note": "China's monthly statistics give thermal power as one figure (mostly coal, with gas, biomass and waste), "
                      "so gas and coal can't be shown apart."},
    "WA": {"name": "Western Australia", "gas": "Gas",
           "source": "AEMO WA: facility output (facility-scada, before the October 2023 reform) by fuel from a hand-made facility table",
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


def meti_get(url):
    """METI's server sometimes answers gzip-accepting requests with an empty body, so ask for the plain file."""
    req = urllib.request.Request(url, headers={"User-Agent": G.UA, "Referer": METI + "results_archive.html"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def sheet_month(sn):
    """'2019.4' -> (2019, 4); 'H28.4' (Heisei 28) -> (2016, 4); 'R1.5' (Reiwa 1) -> (2019, 5)."""
    sn = nfkc(sn)
    m = re.fullmatch(r"(\d{4})\.(\d{1,2})", sn)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"([HR])(\d{1,2})\.(\d{1,2})", sn)
    if m:
        return (1988 if m.group(1) == "H" else 2018) + int(m.group(2)), int(m.group(3))
    return None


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
                raw = meti_get(url)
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
            sm = sheet_month(sn)
            if not sm:
                continue
            k = ym(*sm)
            if not (first <= k <= last):
                continue
            rows = list(wb[sn].iter_rows(values_only=True))
            hi = next((i for i, r in enumerate(rows[:10]) if r and nfkc(r[0]) in ("事業者名", "事業社名")), None)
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
                # the first match only: forward-filled group names run on into empty columns after 計
                if g.startswith("火力") and s_ == "石炭":
                    col.setdefault("coal", j)
                elif g.startswith("火力") and s_ == "LNG":
                    col.setdefault("lng", j)
                elif g == "計" and not s_:
                    col.setdefault("all", j)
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
        time.sleep(8)
    return {"JP": out}


# ---------------------------------------------------------------- New Zealand
def fetch_nz(first, last):
    """Generation_MD month files; older files call the date column Trading_date, so headers are matched in any case."""
    out = {}
    unknown = set()
    for y, m in month_iter(first, last):
        k = ym(y, m)
        try:
            body = G.get(f"{G.NZ_BLOB}/{G.NZ_GEN}{y}{m:02d}_Generation_MD.csv", timeout=300)
        except urllib.error.HTTPError as e:
            note(f"NZ: {k}: {e}")
            continue
        rd = csv.reader(io.StringIO(body.decode("utf-8", "replace")))
        hdr = next(rd)
        ix = {h.strip().lower(): i for i, h in enumerate(hdr)}
        tps = [ix[f"tp{j}"] for j in range(1, 51) if f"tp{j}" in ix]
        g_ = c_ = t = 0.0
        days = set()
        for r in rd:
            try:
                d = r[ix["trading_date"]].strip()
                fuel = G.NZ_FUEL.get(r[ix["fuel_code"]].strip().lower())
            except (KeyError, IndexError):
                continue
            if not fuel:
                unknown.add(r[ix["fuel_code"]])
                continue
            if not d.startswith(k):
                continue
            kwh = 0.0
            for j in tps:
                v = r[j] if j < len(r) else ""
                if v:
                    try:
                        kwh += float(v)
                    except ValueError:
                        pass
            mwh = kwh / 1000
            days.add(d)
            if fuel == "Gas":
                g_ += mwh
            elif fuel == "Coal":
                c_ += mwh
            t += mwh
        n = (date(y + (m == 12), m % 12 + 1, 1) - date(y, m, 1)).days
        if len(days) < n or t <= 0:
            note(f"NZ: {k}: {len(days)} of {n} days; skipped")
            continue
        out[k] = [round(g_), round(c_), round(t)]
        time.sleep(0.2)
    if unknown:
        note(f"NZ: fuel codes left out: {sorted(unknown)}")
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
    """{file name: url} of a month's MMSDM archive. Names are PUBLIC_DVD_<TABLE>_<date>.zip up to mid-2024 and
    PUBLIC_ARCHIVE#<TABLE>#FILEnn#<date>.zip after (# written %23 in links)."""
    url = f"{MMSDM}{y}/MMSDM_{y}_{m:02d}/MMSDM_Historical_Data_SQLLoader/DATA/"
    t = G.get(url, timeout=120).decode("utf-8", "replace")
    out = {}
    for n in re.findall(r'href="([^"]+\.zip)"', t, re.I):
        name = urllib.parse.unquote(n.rsplit("/", 1)[-1])
        out[name] = n if n.startswith("http") else "https://nemweb.com.au" + n
    return out


def mmsdm_pick(files, table):
    """All files of one table (the new archive splits big tables into FILE01, FILE02, ...)."""
    pat = re.compile(r"^PUBLIC_(?:DVD_" + table + r"_\d{12}|ARCHIVE#" + table + r"#FILE\d+#\d{12})\.zip$", re.I)
    return [u for n, u in sorted(files.items()) if pat.match(n)]


NEM_REF = {"fuel": {}, "reg": {}, "loaded": set()}
NEM_REF_YM = None   # a recent month whose archive has all three reference tables (set by main)


def nem_refs(y, m, files=None):
    """Adds the month's GENUNITS energy sources, DUALLOC and DUDETAILSUMMARY to NEM_REF, table by table."""
    if (y, m) in NEM_REF["loaded"]:
        return
    NEM_REF["loaded"].add((y, m))
    files = files or mmsdm_listing(y, m)
    gen_src = {}
    for u in mmsdm_pick(files, "GENUNITS"):
        try:
            for h, c in mmsdm_rows(G.get(u, timeout=120), "GENUNITS"):
                if "CO2E_ENERGY_SOURCE" in h and c[h["CO2E_ENERGY_SOURCE"]]:
                    gen_src[c[h["GENSETID"]]] = c[h["CO2E_ENERGY_SOURCE"]]
        except Exception as e:  # noqa
            note(f"NEM: {ym(y, m)}: GENUNITS: {type(e).__name__}")
    for u in mmsdm_pick(files, "DUALLOC"):
        try:
            for h, c in mmsdm_rows(G.get(u, timeout=120), "DUALLOC"):
                src = gen_src.get(c[h["GENSETID"]])
                if src:
                    NEM_REF["fuel"][c[h["DUID"]]] = src
        except Exception as e:  # noqa
            note(f"NEM: {ym(y, m)}: DUALLOC: {type(e).__name__}")
    for u in mmsdm_pick(files, "DUDETAILSUMMARY"):
        try:
            for h, c in mmsdm_rows(G.get(u, timeout=120), "DUDETAILSUMMARY"):
                NEM_REF["reg"][c[h["DUID"]]] = (c[h["REGIONID"]], c[h["DISPATCHTYPE"]])
        except Exception as e:  # noqa
            note(f"NEM: {ym(y, m)}: DUDETAILSUMMARY: {type(e).__name__}")


def fetch_nem(first, last):
    out = defaultdict(dict)
    if NEM_REF_YM:   # a recent month first: its tables hold the units of earlier years too
        try:
            nem_refs(int(NEM_REF_YM[:4]), int(NEM_REF_YM[5:7]))
        except Exception as e:  # noqa
            note(f"NEM: reference month {NEM_REF_YM}: {type(e).__name__} {e}")
    for y, m in month_iter(first, last):
        k = ym(y, m)
        try:
            files = mmsdm_listing(y, m)
        except Exception as e:  # noqa
            note(f"NEM: {k}: no archive listing ({e})")
            continue
        nem_refs(y, m, files)
        fuel_of, reg_of = NEM_REF["fuel"], NEM_REF["reg"]
        scada = mmsdm_pick(files, "DISPATCH_UNIT_SCADA")
        if not scada:
            note(f"NEM: {k}: no DISPATCH_UNIT_SCADA file")
            continue
        acc = defaultdict(lambda: [0.0, 0.0, 0.0])
        unknown = defaultdict(float)
        n_int = set()
        for su in scada:
            for h, c in mmsdm_rows(G.get(su, timeout=600), "UNIT_SCADA"):
                try:
                    mw = float(c[h["SCADAVALUE"]])
                except (ValueError, KeyError):
                    continue
                if mw <= 0:
                    continue
                t = datetime.strptime(c[h["SETTLEMENTDATE"]], "%Y/%m/%d %H:%M:%S") - timedelta(minutes=5)
                if ym(t.year, t.month) != k:
                    continue
                n_int.add(t)
                duid = c[h["DUID"]]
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
        for ru in mmsdm_pick(files, "ROOFTOP_PV_ACTUAL"):
            roof = defaultdict(dict)
            for h, c in mmsdm_rows(G.get(ru, timeout=300), "ACTUAL"):
                try:
                    reg, ts, typ, p = c[h["REGIONID"]], c[h["INTERVAL_DATETIME"]], c[h["TYPE"]], float(c[h["POWER"]] or 0)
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
        tot = [sum(acc[a][i] for a in acc) for i in range(3)]
        if len(n_int) < days_in * 288 * 0.98 or tot[2] <= 0:
            note(f"NEM: {k}: {len(n_int)} of {days_in * 288} intervals, {tot[2]:,.0f} MWh placed; skipped")
            continue
        for area, (g_, c_, t) in acc.items():
            out[area][k] = [round(g_), round(c_), round(t)] + ([] if roof_ok else [0])
        out["NEM"][k] = [round(v) for v in tot] + ([] if roof_ok else [0])
        lost = sum(unknown.values())
        if lost > 0.005 * tot[2]:
            top = sorted(unknown.items(), key=lambda kv: -kv[1])[:5]
            note(f"NEM: {k}: {lost:,.0f} MWh ({lost / (tot[2] + lost):.1%}) from units without a region or that are loads: "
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
        out[k] = [round(g_), round(c_), round(t + roof)] + ([] if roof else [0])
        print(f"WA {k}: gas {g_ / (t + roof):.1%}, coal {c_ / (t + roof):.1%}", flush=True)
        time.sleep(0.5)
    if unknown:
        top = sorted(unknown.items(), key=lambda kv: -kv[1])[:15]
        note("WA: facilities counted as Other (add them to WA_FUEL if they burn gas or coal): "
             + ", ".join(f"{c} {v:,.0f} MWh" for c, v in top))
    return {"WA": out}


# ---------------------------------------------------------------- KR
KR_FUELS = ["Nuclear", "Coal", "LNG", "Oil", "Hydro", "Pumped storage", "Wind", "Solar", "Biomass", "Other RES", "Other non-RES",
            "PPA (outside the market)"]


def fetch_kr(first, last):
    """South Korea by month from EPSIS (the table behind its 전력거래량 연료원별 page: every month since 2002 in one call)."""
    import http.cookiejar
    page = META["KR"]["url"]
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def post(url, data=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": G.UA, "Referer": page, "X-Requested-With": "XMLHttpRequest"})
        with op.open(req, timeout=180) as r:
            return r.read().decode("utf-8", "replace")
    post(page)
    t = post("https://epsis.kpx.or.kr/epsisnew/selectEkmaPtdBft.ajax", urllib.parse.urlencode({"selYear": "N", "selRegion": "1"}).encode())
    mix, months = {}, {}
    for blk in t.split("gridData.push")[:-1]:
        per = re.findall(r'year = "(\d{4})/(\d{2})"', blk)
        if not per:
            continue
        k = f"{per[-1][0]}-{per[-1][1]}"
        if not (first <= k <= last):
            continue
        c = {}
        for name, v in re.findall(r'(c\d+) = textFormmat\("([^"]*)"', blk):
            try:
                c[name] = float(v) * 1000   # GWh -> MWh
            except ValueError:
                c[name] = 0.0
        g = lambda *ks: sum(c.get(x, 0.0) for x in ks)   # noqa: E731
        if g("c8") <= 0:
            continue
        ppa = max(0.0, g("c10") - g("c8")) if c.get("c10") else g("c9")
        row = [g("c1"), g("c23", "c92"), g("c5"), g("c4"), g("c95"), g("c6"), g("c94"), g("c93"), g("c97"), g("c91", "c96", "c98"), g("c7"), ppa]
        mix[k] = [round(x, 1) for x in row]
        months[k] = [round(g("c5"), 1), round(g("c23", "c92"), 1), round(sum(row), 1)]
    note(f"KR: {len(mix)} months ({min(mix) if mix else '-'} to {max(mix) if mix else '-'})")
    return {"KR": months}, {"KR": (KR_FUELS, mix)}


# ---------------------------------------------------------------- India (CEA)
IN_FUELS = ["Coal", "Lignite", "Gas", "Oil", "Nuclear", "Hydro", "Small hydro", "Wind", "Solar", "Biomass", "Bagasse", "Other RE"]
IN_FIRST = "2018-04"
ONLY = set()   # --months
CEA_RE_LIST = META["IN"]["url2"]
IN_RE = ["Wind", "Solar", "Biomass", "Bagasse", "Small hydro", "Other RE"]


def http_get(url, ref=None, timeout=120, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": G.UA, "Referer": ref or url, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                raise
            if i == tries - 1:
                raise
        except Exception:  # noqa
            if i == tries - 1:
                raise
        time.sleep(4 * (i + 1))


def pdf_text(b):
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b)
        f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, timeout=120).stdout


def _floats(line):
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.\d+", line)]


def _pct_pair(v):
    """(this month, a year earlier) from a row holding them next to the "% of same period last year" column, which
    tells which of the two comes first; None if the row has no such three."""
    for i in range(len(v) - 2):
        x, y, p = v[i], v[i + 1], v[i + 2]
        if x > 0 and y > 0:
            if abs(x / y * 100 - p) <= max(0.6, 0.005 * p):
                return x, y
            if abs(y / x * 100 - p) <= max(0.6, 0.005 * p):
                return y, x
    return None


def parse_cea_re_fy(text):
    """The 2018-19 layout: a table with every month of the fiscal year so far (Apr-18 ... Oct-18 | cumulative | Oct-17 |
    cumulative) -> {month of the fiscal year (1 = April): {source: (that month GWh, same month a year earlier GWh or
    None)}}, or None. The year-earlier figure is there only for the report's own month."""
    lines = text.splitlines()
    for i, l in enumerate(lines):
        toks = re.findall(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-\d{2}\b", l)
        if len(toks) >= 2 and toks[0].startswith("Apr"):
            n = len(toks) - 1
            lab = {"Wind": "Wind", "Solar": "Solar", "Biomass": "Biomass", "Bagasse": "Bagasse", "SHP": "Small hydro",
                   "Small": "Small hydro", "Others": "Other RE", "Total": "Total"}
            d = {}
            block = lines[i + 1:i + 30]
            for j, l2 in enumerate(block):
                m = re.match(r"\s*(?:\d+\s+)?(Wind|Solar|Biomass|Bagasse|SHP|Small|Others?|Total)\b", l2)
                if not m:
                    continue
                v = _floats(l2)
                for l3 in block[j + 1:j + 3]:   # a label that wraps ("Small / numbers / 5 Hydro ...") carries on below
                    if len(v) >= n + 3 or re.match(r"\s*(?:\d+\s+)?(Wind|Solar|Biomass|Bagasse|SHP|Small|Others?|Total)\b", l3):
                        break
                    v = v + _floats(l3)
                key = lab["Others" if m.group(1) == "Other" else m.group(1)]
                if len(v) >= n + 2 and key not in d:
                    d[key] = v
            if not (all(k in d for k in IN_RE) and "Total" in d):
                return None
            out = {}
            for j in range(n):
                row = {k: (d[k][j], d[k][n + 1] if j == n - 1 else None) for k in IN_RE}
                if abs(sum(x[0] for x in row.values()) - d["Total"][j]) <= max(2, 0.002 * d["Total"][j]):
                    out[j + 1] = row
            return out or None
    return None


def parse_cea_re(text):
    """The all-India figures of CEA's monthly renewable report -> {source: (this month GWh, same month a year earlier
    GWh)} for the six sources other than large hydro, or None. The report's layout changed several times:
      - a summary table, with or without capacity columns and large hydro, the two months in either order (2020 on);
      - a table of every month of the fiscal year so far (2018-19);
      - one page per source, each with an "All India Total" row (2020);
      - a source-wise page with all six sources on one "All India Total" row (2016-2019).
    Each is checked against its total."""
    lines = text.splitlines()
    ok = lambda d, t: abs(sum(d[k][0] for k in IN_RE) - t) <= max(2, 0.002 * t)   # noqa: E731
    # summary table
    for s0 in [i for i, l in enumerate(lines) if re.search(r"Summary of All India (Total )?Renewable Energy", l) and "…" not in l]:
        rows, has_lh = [], False
        for l in lines[s0 + 1:s0 + 90]:
            if re.search(r"Large", l):
                has_lh = True
            pr = _pct_pair(_floats(l))
            if pr:
                rows.append(pr)
            if len(rows) >= (9 if has_lh else 7):
                break
        order = ["Wind", "Solar", "Biomass", "Bagasse", "Small hydro"] + (["LH"] if has_lh else []) + ["Other RE"]
        if len(rows) < len(order) + 1:
            continue
        d = dict(zip(order, rows))
        lh = d["LH"][0] if has_lh else 0
        if any(ok(d, t[0]) or ok(d, t[0] - lh) for t in rows[len(order):]):
            return {k: d[k] for k in IN_RE}
    # fiscal-year table (2018-19)
    fy = parse_cea_re_fy(text)
    if fy and all(v[1] is not None for v in fy[max(fy)].values()):
        return fy[max(fy)]
    # one page per source: total, wind, solar, biomass, bagasse, small hydro, others
    tot = [_floats(l) for l in lines if re.match(r"\s*All India Total", l)]
    tot = [v for v in tot if len(v) == 4]
    if len(tot) >= 7:
        cur_first = tot[2][0] >= tot[2][1]   # solar grows year on year
        pick = (lambda v: (v[0], v[1])) if cur_first else (lambda v: (v[1], v[0]))   # noqa: E731
        d = {k: pick(v) for k, v in zip(IN_RE, tot[1:7])}
        if ok(d, pick(tot[0])[0]):
            return d
    # source-wise page: all six sources on one row
    for l in lines:
        if "All India Total" in l:
            v = _floats(l)
            if len(v) >= 14:
                v = v[-14:]
                d = {k: (v[2 * i], v[2 * i + 1]) for i, k in enumerate(IN_RE)}
                if ok(d, v[12]):
                    return d
    return None


DGR_ROWS = ["COAL", "LIGNITE", "NATURAL GAS", "DIESEL", "HIGH SPEED DIESEL", "NAPTHA", "MULTI FUEL", "NUCLEAR", "HYDRO", "BHUTAN IMP."]


def parse_dgr17(text):
    """Subreport 17 -> {row: this month's actual GWh to date}."""
    out = {}
    for l in text.splitlines():
        m = re.match(r"\s*(" + "|".join(re.escape(r) for r in sorted(DGR_ROWS, key=len, reverse=True)) + r")\s+(.*)$", l)
        if not m:
            continue
        v = [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.\d+", m.group(2))]
        if len(v) == 7:
            out[m.group(1)] = v[4]
    return out if "COAL" in out and "HYDRO" in out else None


def dgr_month(y, m):
    """The month's conventional generation from the report of its last day (or one of the two days before)."""
    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).day
    for d in (last, last - 1, last - 2):
        u = f"https://npp.gov.in/public-reports/cea/daily/dgr/{d:02d}-{m:02d}-{y}/dgr17-{y}-{m:02d}-{d:02d}.pdf"
        try:
            got = parse_dgr17(pdf_text(http_get(u, ref="https://npp.gov.in/publishedReports")))
        except Exception:  # noqa
            got = None
        if got:
            return got, d, last
    return None, None, last


def parse_dgr17_full(text):
    """Subreport 17 -> {row: (this month's actual GWh to date, this fiscal year's actual GWh to date)}."""
    out = {}
    for l in text.splitlines():
        m = re.match(r"\s*(" + "|".join(re.escape(r) for r in sorted(DGR_ROWS, key=len, reverse=True)) + r")\s+(.*)$", l)
        if m:
            v = [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.\d+", m.group(2))]
            if len(v) == 7:
                out[m.group(1)] = (v[4], v[6])
    return out if "COAL" in out and "HYDRO" in out else None


def dgr_day(d):
    u = f"https://npp.gov.in/public-reports/cea/daily/dgr/{d:%d-%m-%Y}/dgr17-{d:%Y-%m-%d}.pdf"
    try:
        return parse_dgr17_full(pdf_text(http_get(u, ref="https://npp.gov.in/publishedReports", tries=1)))
    except Exception:  # noqa
        return None


CEA_EXEC_LIST = "https://cea.nic.in/reports/dashboardView?headingId=107&subHeadingId=1003&subSubHeadingId=10071&lang=en"


def cea_exec_month(k):
    """CEA's monthly Executive Summary, table 1 (Electricity Generation, BU): the month's thermal, nuclear and hydro
    in GWh, or None."""
    t = http_get(CEA_EXEC_LIST, ref="https://cea.nic.in/").decode("utf-8", "replace")
    tok = None
    for kk, row in re.findall(r'<tr class="report-item"[^>]*data-date="(\d{4}-\d{2})"[^>]*>(.*?)</tr>', t, re.S):
        tk = re.findall(r"download-pdf/en/([0-9a-f-]{36})", row)
        if kk == k and tk:
            tok = tk[0]
            break
    if not tok:
        return None
    tx = pdf_text(http_get("https://cea.nic.in/api/dashboardReports/download-pdf/en/" + tok, ref=CEA_EXEC_LIST))
    for hit in re.finditer("Electricity Generation for", tx):   # the contents page names the table first
        out = {}
        for l in tx[hit.start():hit.start() + 3000].splitlines():
            m = re.match(r"\s*(Thermal|Nuclear|Hydro)\s+(.*)$", l)
            v = _floats(m.group(2)) if m else []
            if m and len(v) >= 3 and m.group(1) not in out:
                out[m.group(1)] = v[2] * 1000   # this month's achievement, BU -> GWh
        if len(out) == 3:
            return out
    return None


def in_gap_month(y, m, known):
    """A month without the daily reports of its last days (Mar-May 2020). Thermal, nuclear and hydro come from CEA's
    monthly executive summary; thermal is split into coal, lignite, gas and oil by the fuel shares in CEA's daily
    reports for the gap: the fiscal-year-to-date of the first report after it, less that report's own month and the
    months already known in between; failing that, the month to date of the last report within the month.
    -> ({row: GWh}, description) or (None, None)"""
    ex = cea_exec_month(ym(y, m))
    if not ex:
        return None, None
    fy0 = y if m >= 4 else y - 1
    fy_end = date(fy0 + 1, 3, 31)
    d0 = date(y + (m == 12), m % 12 + 1, 1)
    shares, how = None, ""
    for i in range(0, 62):
        d = d0 + timedelta(days=i)
        if d > fy_end:
            break
        r = dgr_day(d)
        if r:
            agg = {f: r[f][1] - r[f][0] for f in r}
            for (ky, km), row in known.items():
                kd = date(ky, km, 1)
                if date(fy0, 4, 1) <= kd < date(d.year, d.month, 1) and (ky, km) != (y, m):
                    for f, v in row.items():
                        agg[f] = agg.get(f, 0) - v
            shares, how = agg, f"the fuel shares in CEA's daily report of {d:%d %b %Y} (fiscal year to date, less the months known)"
            break
    if shares is None:
        for i in range(1, 31):
            d = d0 - timedelta(days=i)
            if d.month != m:
                break
            r = dgr_day(d)
            if r:
                shares, how = {f: r[f][0] for f in r}, f"the fuel shares in CEA's daily report of {d:%d %b %Y} (month to date)"
                break
    if shares is None:
        return None, None
    th = ["COAL", "LIGNITE", "NATURAL GAS", "NAPTHA", "DIESEL", "HIGH SPEED DIESEL", "MULTI FUEL"]
    tot = sum(max(0.0, shares.get(f, 0.0)) for f in th)
    if tot <= 0:
        return None, None
    out = {f: ex["Thermal"] * max(0.0, shares.get(f, 0.0)) / tot for f in th}
    out["NUCLEAR"], out["HYDRO"] = ex["Nuclear"], ex["Hydro"]
    return out, how


def cea_re_reports():
    """{YYYY-MM: report token} of the monthly renewable reports listed on CEA's reports dashboard."""
    t = http_get(CEA_RE_LIST, ref="https://cea.nic.in/").decode("utf-8", "replace")
    out = {}
    for k, row in re.findall(r'<tr class="report-item"[^>]*data-date="(\d{4}-\d{2})"[^>]*>(.*?)</tr>', t, re.S):
        name = re.findall(r'report-name-cell">(.*?)</td>', row, re.S)
        name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", name[0])).strip() if name else ""
        tok = re.findall(r"download-pdf/en/([0-9a-f-]{36})", row)
        if tok and name in ("Monthly Renewable Energy Generation", "Monthly Report of Renewable Generation"):
            out.setdefault(k, tok[0])
    return out


def fetch_in(first, last, have=(), prev_mix=None):
    """India by month: CEA's renewable report and the month-end daily report, months not stored yet."""
    reps = cea_re_reports()
    note(f"IN: {len(reps)} monthly renewable reports listed ({min(reps) if reps else '-'} to {max(reps) if reps else '-'})")
    re_cache = {}

    def re_of(k):
        if k not in re_cache:
            try:
                re_cache[k] = parse_cea_re(pdf_text(http_get("https://cea.nic.in/api/dashboardReports/download-pdf/en/" + reps[k], ref=CEA_RE_LIST)))
            except Exception as e:  # noqa
                note(f"IN: renewable report {k} failed: {type(e).__name__}: {str(e)[:100]}")
                re_cache[k] = None
            if re_cache[k] is None:
                note(f"IN: renewable report {k} not read")
        return re_cache[k]
    mix, months, n = {}, {}, 0
    prev_mix = prev_mix or {}
    for y_, m_ in month_iter(max(first, IN_FIRST), last):
        k = ym(y_, m_)
        if k in have or (ONLY and k not in ONLY):
            continue
        y, m = int(k[:4]), int(k[5:])
        nxt = ym(y + 1, m)
        ren = None
        if k in reps and re_of(k):
            ren = {s_: v[0] for s_, v in re_of(k).items()}
        elif nxt in reps and re_of(nxt):
            ren = {s_: v[1] for s_, v in re_of(nxt).items()}
        else:   # a later report of the same fiscal year in the 2018-19 layout lists every month so far
            fy0 = y if m >= 4 else y - 1
            for y2, m2 in month_iter(k, ym(fy0 + 1, 3)):
                k2 = ym(y2, m2)
                if k2 == k or k2 not in reps:
                    continue
                try:
                    fy = parse_cea_re_fy(pdf_text(http_get("https://cea.nic.in/api/dashboardReports/download-pdf/en/" + reps[k2], ref=CEA_RE_LIST)))
                except Exception:  # noqa
                    fy = None
                idx = (m - 4) % 12 + 1
                if fy and idx in fy:
                    ren = {s_: v[0] for s_, v in fy[idx].items()}
                    note(f"IN: {k} renewables from the {k2} report's fiscal-year table")
                    break
        if ren is None:
            continue
        conv, day, lastd = dgr_month(y, m)
        if not conv:
            known = {(int(kk[:4]), int(kk[5:])): {"COAL": r[0] / 1000, "LIGNITE": r[1] / 1000, "NATURAL GAS": r[2] / 1000, "DIESEL": r[3] / 1000}
                     for kk, r in list(prev_mix.items()) + list(mix.items())}
            conv, how = in_gap_month(y, m, known)
            if not conv:
                note(f"IN: {k} daily report not found")
                continue
            day = lastd
            note(f"IN: {k} from CEA's executive summary, thermal split by {how}")
        if day != lastd:
            note(f"IN: {k} from the report of day {day} (of {lastd})")
        g = lambda *ks: sum(conv.get(x, 0.0) for x in ks)   # noqa: E731
        row = [g("COAL"), g("LIGNITE"), g("NATURAL GAS", "NAPTHA"), g("DIESEL", "HIGH SPEED DIESEL", "MULTI FUEL"), g("NUCLEAR"), g("HYDRO"),
               ren["Small hydro"], ren["Wind"], ren["Solar"], ren["Biomass"], ren["Bagasse"], ren["Other RE"]]
        row = [round(x * 1000, 1) for x in row]   # GWh (MU) -> MWh
        mix[k] = row
        months[k] = [row[2], round(row[0] + row[1], 1), round(sum(row), 1)]
        n += 1
        time.sleep(0.5)
    note(f"IN: {n} new months")
    return {"IN": months}, {"IN": (IN_FUELS, mix)}


# ---------------------------------------------------------------- China (NBS)
CN_FUELS = ["Thermal (coal and gas)", "Hydro", "Nuclear", "Wind", "Solar", "Other"]
NBS_LIST = "https://www.stats.gov.cn/english/PressRelease/"
MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def nbs_releases(first, max_pages=150):
    """[(YYYY-MM or 'YYYY-01+02', url)] of NBS's Industrial Production Operation releases, newest first, back to first."""
    out, seen = [], set()
    for i in range(max_pages):
        u = NBS_LIST + ("index.html" if i == 0 else f"index_{i}.html")
        try:
            t = http_get(u, ref=NBS_LIST, timeout=60, tries=4).decode("utf-8", "replace")
        except Exception as e:  # noqa
            note(f"CN: list page {i} failed: {type(e).__name__}")
            break
        dates = re.findall(r'href="\./(20\d{2})(\d{2})/t', t)   # the releases' own links, not the page's menu
        for h, title in re.findall(r'href="([^"]+)"[^>]*>([^<]*Industrial Production[^<]*)<', t):
            tl = re.sub(r"\s+", " ", title).lower()
            y = re.findall(r"(20\d{2})", tl)
            if not y:
                continue
            y = int(y[-1])
            if ("january" in tl and "february" in tl) or "first two months" in tl:
                k = f"{y}-01+02"
            else:
                ms = [j for j, n_ in enumerate(MONTHS_EN) if n_ in tl]
                if len(ms) != 1:
                    continue
                k = ym(y, ms[0] + 1)
            if k in seen:
                continue
            seen.add(k)
            out.append((k, h if h.startswith("http") else NBS_LIST + h.lstrip("./")))
        if dates and min(f"{a}-{b}" for a, b in dates) < first:
            break
        time.sleep(1)
    return out


def parse_nbs(html):
    """Electricity rows of a release -> {fuel: GWh-equivalent in 100 million kWh} for the month (first column)."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.replace("&nbsp;", " ")))
    pat = {"total": r"Electricity generation[^()]*\(100 million (?:kilowatt-hours|kWh)\)\s*(-?[\d.]+)",
           "Thermal (coal and gas)": r"Thermal power\s*\(100 million (?:kilowatt-hours|kWh)\)\s*(-?[\d.]+)",
           "Hydro": r"Hydro-?\s?power\s*\(100 million (?:kilowatt-hours|kWh)\)\s*(-?[\d.]+)",
           "Nuclear": r"Nuclear[- ]?\s?power\s*\(100 million (?:kilowatt-hours|kWh)\)\s*(-?[\d.]+)",
           "Wind": r"Wind[- ]?\s?power\s*\(100 million (?:kilowatt-hours|kWh)\)\s*(-?[\d.]+)",
           "Solar": r"Solar[- ]?\s?power\s*\(100 million (?:kilowatt-hours|kWh)\)\s*(-?[\d.]+)"}
    out = {}
    for k, p in pat.items():
        m = re.search(p, t, re.I)
        if m:
            out[k] = float(m.group(1))
    return out if all(k in out for k in ("Thermal (coal and gas)", "Hydro", "Wind", "Solar")) else None


def fetch_cn(first, last, have=()):
    rels = nbs_releases(first)
    note(f"CN: {len(rels)} releases listed ({rels[-1][0] if rels else '-'} to {rels[0][0] if rels else '-'})")
    mix, months = {}, {}
    for k, url in rels:
        ks = [k[:4] + "-01", k[:4] + "-02"] if k.endswith("+02") else [k]
        if all(x in have for x in ks) or ks[-1] < first or ks[0] > last:
            continue
        try:
            v = parse_nbs(http_get(url, ref=NBS_LIST, timeout=60, tries=4).decode("utf-8", "replace"))
        except Exception as e:  # noqa
            note(f"CN: {k} failed: {type(e).__name__}")
            continue
        if not v:
            note(f"CN: {k} has no electricity rows")
            continue
        parts = sum(v.get(f, 0.0) for f in CN_FUELS[:-1])
        other = max(0.0, v.get("total", parts) - parts)
        row = [v.get(f, 0.0) for f in CN_FUELS[:-1]] + [other]
        days = [(date(int(x[:4]) + (x[5:] == "12"), int(x[5:]) % 12 + 1, 1) - timedelta(days=1)).day for x in ks]
        for x, dd in zip(ks, days):
            r = [round(z * 1e5 * dd / sum(days), 1) for z in row]   # 100 million kWh -> MWh
            mix[x] = r
            months[x] = [0.0, 0.0, round(sum(r), 1)]
        time.sleep(1)
    note(f"CN: {len(mix)} new months")
    return {"CN": months}, {"CN": (CN_FUELS, mix)}


# ---------------------------------------------------------------- main
def load(path=OUT):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"areas": {}}


def save(ds):
    ds["about"] = ("Monthly gas, coal and all generation (MWh) for the Gas vs coal chart, further back than the daily "
                   "generation data, and the whole monthly mix for areas without daily data (fuels, mix); written by "
                   "scripts/fetch_apac_gen_monthly.py.")
    ds["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for k, a in ds["areas"].items():
        a.update({kk: vv for kk, vv in META.get(k.split("-")[0] if k not in META else k, {}).items() if kk != "name"})
        if "mix" in a and "fuels" not in a:
            del a["mix"]
        a["name"] = META.get(k, {}).get("name", a.get("name", k))
        a["months"] = dict(sorted(a.get("months", {}).items()))
        if "mix" in a:
            a["mix"] = dict(sorted(a["mix"].items()))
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
    ap.add_argument("--months", default=None, help="India only: just these months, comma-separated YYYY-MM (read again even if stored)")
    ap.add_argument("--merge", default=None, help="overlay the areas and months of this file onto the current one")
    a = ap.parse_args()
    ds = load()
    if a.merge:
        new = load(a.merge)
        for k, v in new.get("areas", {}).items():
            cur = ds["areas"].setdefault(k, {"months": {}})
            cur.setdefault("months", {}).update(v.get("months", {}))
            if v.get("mix"):
                cur["fuels"] = v["fuels"]
                cur.setdefault("mix", {}).update(v["mix"])
        save(ds)
        print(f"merged {len(new.get('areas', {}))} area(s)")
        return
    today = datetime.now(timezone.utc).date()
    last_full = ym((today.replace(day=1) - timedelta(days=1)).year, (today.replace(day=1) - timedelta(days=1)).month)
    for area in [x.strip() for x in a.areas.split(",") if x.strip()]:
        if area in ("KR", "IN", "CN"):
            have = set() if a.frm else set(ds["areas"].get(area, {}).get("mix", {}))   # --from: read everything from there again
            if area == "IN":   # the latest months again too: CEA revises its renewable figures for a while
                have -= {ym(*x) for x in month_iter(ym(today.year - (today.month <= 3), (today.month - 4) % 12 + 1), last_full)}
            try:
                if area == "KR":
                    got, mixes = fetch_kr(a.frm or "2002-01", ym(today.year, today.month))
                elif area == "IN":
                    if a.months:
                        ONLY.update(x.strip() for x in a.months.split(","))
                        have = set()
                    got, mixes = fetch_in(a.frm or IN_FIRST, last_full, have, ds["areas"].get("IN", {}).get("mix", {}))
                else:
                    got, mixes = fetch_cn(a.frm or ym(today.year - 1, today.month), last_full, have)
            except Exception as e:  # noqa
                note(f"{area} failed: {type(e).__name__}: {str(e)[:150]}")
                continue
            for k, (fuels, mix) in mixes.items():
                cur = ds["areas"].setdefault(k, {"months": {}})
                if cur.get("fuels") and cur["fuels"] != fuels:
                    cur["mix"] = {}
                cur["fuels"] = fuels
                cur.setdefault("mix", {}).update(mix)
        elif area == "JP":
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
            if area == "NEM":
                global NEM_REF_YM
                NEM_REF_YM = last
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

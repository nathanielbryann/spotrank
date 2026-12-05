"""Generation by fuel for the Asia-Pacific Market data: site/data/apac_gen.json.

Daily energy (MWh) per fuel or plant type, per area and local day:
- NZ: Electricity Authority, generation output by plant (Generation_MD), half-hourly metered output in kWh with each
  plant's fuel. Published monthly, so the latest month is the one before last. CC BY 4.0.
- SG: EMC, metered generation by facility type (gross injection, MWh per half-hour). Published about two weeks
  after the day.
- NEM regions (QLD, NSW, VIC, SA, TAS): AEMO's unit output (DISPATCH_UNIT_SCADA, 5-minute MW per unit, daily
  archive files on NEMweb, which keep about 13 months) grouped by each unit's fuel from AEMO's NEM Registration and
  Exemption List, plus AEMO's rooftop solar estimates (ROOFTOP_PV ACTUAL, half-hourly MW per region). Batteries count
  when discharging; loads and pumping are left out. Units missing from the current list are left out (it has no region or fuel for them).
- WA (the SWIS): AEMO WA's facility output (FacilityScada, 5-minute MWh per facility, monthly files from October 2023)
  grouped by a hand-made facility -> fuel table (WA_FUEL below; AEMO WA's facility list has no fuel), plus AEMO WA's
  rooftop solar estimate (distributed-pv-new, 5-minute MW). Times are interval starts in AWST; the files run on trading
  days (08:00 to 08:00), so each calendar day needs two files near month and year ends.
- Japan (nine JEPX areas): each grid company's area supply-demand actuals (エリア需給実績), published under OCCTO's
  rules as monthly CSVs of 30-minute average MW by source (nuclear, LNG, coal, oil, other thermal, hydro, geothermal,
  biomass, solar, wind, pumped storage, batteries, other) plus solar and wind curtailment. Read by column name (some
  areas add columns); Kyushu labels each half-hour by its end. Chubu's older months come in yearly ZIPs. Hokkaido keeps
  only yesterday's and today's file, so its days start when the daily run starts collecting them. Pumped storage and
  batteries count when generating (positive half-hours); interconnector flows are left out. Values include the grid
  companies' estimates and can be revised.

    python scripts/fetch_apac_gen.py                     # recent months (the daily run)
    python scripts/fetch_apac_gen.py --from 2022-01-01   # history
    python scripts/fetch_apac_gen.py --merge new.json    # overlay another file's days (the history workflow)
"""
import argparse
import csv
import gzip
import io
import zipfile
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "apac_gen.json")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36 (spotrank apac daily; github.com/nathanielbryann/spotrank)")
NZ_BLOB = "https://emidatasets.blob.core.windows.net/publicdata"
NZ_GEN = "Datasets/Wholesale/Generation/Generation_MD/"
EMC = "https://www.nems.emcsg.com"
SUMMARY = []

AREAS = {
    "NZ": {"name": "New Zealand", "tz": "Pacific/Auckland",
           "source": "Electricity Authority, generation output by plant (Generation_MD), CC BY 4.0",
           "url": "https://www.ea.govt.nz/data-and-insights/datasets/wholesale/generation/",
           "note": "Grid-connected plants with metered output; small embedded generation (most rooftop solar) isn't included. Published monthly.",
           "fuels": ["Hydro", "Geothermal", "Wind", "Solar", "Gas", "Coal", "Diesel", "Wood", "Battery"]},
    "SG": {"name": "Singapore", "tz": "Asia/Singapore",
           "source": "Energy Market Company (EMC), metered generation by facility type (gross injection)",
           "url": "https://www.nems.emcsg.com/nems-prices",
           "note": "EMC's facility types. Nearly all of Singapore's power is gas-fired (CCGT, cogeneration, trigeneration); "
                   "steam turbines include waste-to-energy plants; most solar is embedded and not in this data. About two weeks behind.",
           "fuels": ["CCGT/cogen/trigen", "Steam turbine", "Gas turbine", "Storage (net)", "Other"]},
}
NEM_REGIONS = {"QLD1": "NEM-QLD", "NSW1": "NEM-NSW", "VIC1": "NEM-VIC", "SA1": "NEM-SA", "TAS1": "NEM-TAS"}
NEM_FUELS = ["Black coal", "Brown coal", "Gas", "Oil", "Hydro", "Wind", "Solar (utility)", "Rooftop solar", "Battery", "Bioenergy", "Other"]
NEM_NAMES = {"NEM-QLD": "Queensland", "NEM-NSW": "New South Wales", "NEM-VIC": "Victoria", "NEM-SA": "South Australia", "NEM-TAS": "Tasmania"}
for _a, _n in NEM_NAMES.items():
    AREAS[_a] = {"name": _n, "tz": "Etc/GMT-10", "region": _a,
                 "source": "AEMO: unit output (DISPATCH_UNIT_SCADA) by fuel from the NEM Registration and Exemption List; rooftop solar estimates (ROOFTOP_PV ACTUAL)",
                 "url": "https://nemweb.com.au/Reports/Archive/Dispatch_SCADA/",
                 "note": "5-minute unit output in market time (AEST). Batteries count when discharging; loads and pumping aren't counted. "
                         "Rooftop solar is AEMO's estimate. Units no longer in AEMO's registration list are left out. AEMO's archive starts about 13 months back.",
                 "fuels": NEM_FUELS}
WA_FUELS = ["Coal", "Gas", "Oil", "Wind", "Solar (utility)", "Rooftop solar", "Battery", "Bioenergy", "Other"]
AREAS["WA"] = {"name": "Western Australia (SWIS)", "tz": "Australia/Perth",
               "source": "AEMO WA: facility output (FacilityScada) by fuel from a hand-made facility table; rooftop solar estimate (distributed-pv)",
               "url": "https://data.wa.aemo.com.au/public/public-data/datafiles/facility-scada-csv/",
               "note": "5-minute facility output in AWST. AEMO WA's facility list has no fuel, so each facility's fuel was set by hand from its name "
                       "and owner; new facilities fall back to a guess from the name (wind farm, solar, battery) or Other. Batteries count when "
                       "discharging. Bioenergy includes landfill gas and the Kwinana waste-to-energy plant. Rooftop solar is AEMO WA's estimate. "
                       "Data from October 2023 (the new market's start).",
               "fuels": WA_FUELS}
WA_DATA = "https://data.wa.aemo.com.au/public/public-data/datafiles/"
WA_FUEL = {   # set by hand: AEMO WA's facility files carry no fuel
    "Coal": "BW1_BLUEWATERS_G2 BW2_BLUEWATERS_G1 COLLIE_G1 MUJA_G5 MUJA_G6 MUJA_G7 MUJA_G8 MUJA_G1 MUJA_G2 MUJA_G3 MUJA_G4",
    "Gas": "NEWGEN_KWINANA_CCG1 COCKBURN_CCG1 ALINTA_PNJ_U1 ALINTA_PNJ_U2 ALINTA_WGP_U2 ALINTA_WGP_GT ALCOA_WGP TIWEST_COG1 "
           "KWINANA_GT1 KWINANA_GT2 KWINANA_GT3 NEWGEN_NEERABUP_GT1 PERTHENERGY_KWINANA_GT1 KEMERTON_GT11 KEMERTON_GT12 "
           "MUNGARRA_GT1 MUNGARRA_GT2 MUNGARRA_GT3 PRK_AG STHRNCRS_EG PPP_KCP_EG1 SWCJV_WORSLEY_COGEN_COG1 "
           "PINJAR_GT1 PINJAR_GT2 PINJAR_GT3 PINJAR_GT4 PINJAR_GT5 PINJAR_GT7 PINJAR_GT9 PINJAR_GT10 PINJAR_GT11",
    "Oil": "WEST_KALGOORLIE_GT2 WEST_KALGOORLIE_GT3 TESLA_GERALDTON_G1 TESLA_KEMERTON_G1 TESLA_NORTHAM_G1 TESLA_PICTON_G1 NAMKKN_MERR_SG1",
    "Bioenergy": "BIOGAS01 RED_HILL TAMALA_PARK ROCKINGHAM SOUTH_CARDUP KALAMUNDA_SG HENDERSON_RENEWABLE_IG1 BRIDGETOWN_BIOMASS_PLANT "
                 "PHOENIX_KWINANA_WTE_G1 ATLAS GOSNELLS",
    "Wind": "ALINTA_WWF",
}
WA_FUEL = {code: fuel for fuel, codes in WA_FUEL.items() for code in codes.split()}


def wa_fuel_of(code):
    if code in WA_FUEL:
        return WA_FUEL[code]
    if re.search(r"_WF\d*$|WINDFARM|_WIND", code):
        return "Wind"
    if re.search(r"_PV\d*$|SOLAR|_SF\d*$", code):
        return "Solar (utility)"
    if re.search(r"ESR\d*$|BESS|BATT", code):
        return "Battery"
    return "Other"


NEMWEB = "https://nemweb.com.au"
REG_LIST = "https://www.aemo.com.au/-/media/files/electricity/nem/participant_information/nem-registration-and-exemption-list.xlsx"
NZ_FUEL = {"hydro": "Hydro", "hyd": "Hydro", "geo": "Geothermal", "wind": "Wind", "win": "Wind", "solar": "Solar", "sol": "Solar",
           "gas": "Gas", "coal": "Coal", "diesel": "Diesel", "wood": "Wood", "ele": "Battery"}
SG_TYPE = {"CCGT/COGEN/TRIGEN": "CCGT/cogen/trigen", "ST": "Steam turbine", "GT": "Gas turbine", "ESS": "Storage (net)", "OTHERS": "Other"}


JP_FUELS = ["Nuclear", "LNG", "Coal", "Oil", "Other thermal", "Hydro", "Geothermal", "Biomass", "Solar", "Wind",
            "Pumped storage", "Battery", "Other", "Solar curtailed", "Wind curtailed"]
JP_CURTAIL = ["Solar curtailed", "Wind curtailed"]   # not generation: shown apart on the page
# column name (after NFKC) -> fuel; anything else (demand, interconnectors, totals, thermal/biomass curtailment) is ignored
JP_COL = {"原子力": "Nuclear", "火力(LNG)": "LNG", "火力(石炭)": "Coal", "火力(石油)": "Oil", "火力(その他)": "Other thermal",
          "水力": "Hydro", "地熱": "Geothermal", "バイオマス": "Biomass", "太陽光発電実績": "Solar", "太陽光実績": "Solar",
          "太陽光出力制御量": "Solar curtailed", "太陽光抑制量": "Solar curtailed", "風力発電実績": "Wind", "風力実績": "Wind",
          "風力出力制御量": "Wind curtailed", "風力抑制量": "Wind curtailed", "揚水": "Pumped storage", "蓄電池": "Battery", "その他": "Other"}
JP_NET = {"Pumped storage", "Battery"}   # net columns in some areas: only positive half-hours count
JP_AREAS = {  # area -> (code, name, monthly file URL with {ym}, referer)
    "JP-HKD": ("01", "Hokkaido", None, "https://denkiyoho.hepco.co.jp/supply_demand_results.html"),
    "JP-THK": ("02", "Tohoku", "https://setsuden.nw.tohoku-epco.co.jp/common/demand/eria_jukyu_{ym}_02.csv",
               "https://setsuden.nw.tohoku-epco.co.jp/download.html"),
    "JP-TKY": ("03", "Tokyo", "https://www.tepco.co.jp/forecast/html/images/eria_jukyu_{ym}_03.csv",
               "https://www.tepco.co.jp/forecast/html/area_jukyu-j.html"),
    "JP-CHB": ("04", "Chubu", "https://powergrid.chuden.co.jp/denki_yoho_content_data/eria_jukyu_{ym}_04.csv",
               "https://powergrid.chuden.co.jp/denkiyoho/"),
    "JP-HKR": ("05", "Hokuriku", "https://www.rikuden.co.jp/nw/denki-yoho/csv/eria_jukyu_{ym}_05.csv",
               "https://www.rikuden.co.jp/nw/denki-yoho/results_jyukyu.html"),
    "JP-KNS": ("06", "Kansai", "https://www.kansai-td.co.jp/interchange/denkiyoho/area-performance/eria_jukyu_{ym}_06.csv",
               "https://www.kansai-td.co.jp/denkiyoho/area-performance/index.html"),
    "JP-CGK": ("07", "Chugoku", "https://www.energia.co.jp/nw/jukyuu/sys/eria_jukyu_{ym}_07.csv",
               "https://www.energia.co.jp/nw/jukyuu/eria_jukyu.html"),
    "JP-SKK": ("08", "Shikoku", "https://www.yonden.co.jp/nw/supply_demand/csv/eria_jukyu_{ym}_08.csv",
               "https://www.yonden.co.jp/nw/denkiyoho/supply_demand/download.html"),
    "JP-KYS": ("09", "Kyushu", "https://www.kyuden.co.jp/td_area_jukyu/csv/eria_jukyu_{ym}_09.csv",
               "https://www.kyuden.co.jp/td_area_jukyu/jukyu.html"),
}
JP_START = date(2024, 4, 1)
for _k, (_c, _n, _u, _r) in JP_AREAS.items():
    AREAS[_k] = {"name": _n, "tz": "Asia/Tokyo",
                 "source": f"{_n} grid company, area supply-demand actuals (エリア需給実績), 30-minute values by source",
                 "url": _r, "fuels": JP_FUELS, "curtail": JP_CURTAIL,
                 "note": ("The grid company's figures under OCCTO's rules, sent-out basis; they include estimates and can be revised. "
                          "Pumped storage and batteries count when generating; interconnector flows are left out. "
                          "Other thermal: plants that can't be tied to LNG, coal or oil (co-firing, fuel switching). "
                          "Curtailed solar and wind are shown apart, not as generation."
                          + (" Hokkaido keeps only the last two days online, so its data starts when this site began collecting it."
                             if _k == "JP-HKD" else ""))}


def note(m):
    print(m, flush=True)
    SUMMARY.append(m)


def get(url, headers=None, timeout=120, tries=3):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                b = r.read()
                return gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404):
                raise
            last = e
        except Exception as e:  # noqa
            last = e
        time.sleep(3 * (i + 1))
    raise last


def months(a, b):
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


# ---------------------------------------------------------------- New Zealand
def fetch_nz(start, end):
    out = defaultdict(lambda: defaultdict(float))
    unknown = set()
    for y, m in months(start, end):
        url = f"{NZ_BLOB}/{NZ_GEN}{y}{m:02d}_Generation_MD.csv"
        try:
            body = get(url, timeout=300)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
        rd = csv.reader(io.StringIO(body.decode("utf-8", "replace")))
        hdr = next(rd)
        ix = {h: i for i, h in enumerate(hdr)}
        tps = [ix[f"TP{k}"] for k in range(1, 51) if f"TP{k}" in ix]
        for r in rd:
            try:
                d = r[ix["Trading_Date"]]
                fuel = NZ_FUEL.get(r[ix["Fuel_Code"]].strip().lower())
            except (KeyError, IndexError):
                continue
            if not fuel:
                unknown.add(r[ix["Fuel_Code"]])
                continue
            if not (start.isoformat() <= d <= end.isoformat()):
                continue
            kwh = 0.0
            for k in tps:
                v = r[k] if k < len(r) else ""
                if v:
                    try:
                        kwh += float(v)
                    except ValueError:
                        pass
            out[d][fuel] += kwh / 1000
        time.sleep(0.2)
    if unknown:
        note(f"  NZ: fuel codes left out: {sorted(unknown)}")
    return out


# ---------------------------------------------------------------- Singapore
def fetch_sg(start, end):
    out = defaultdict(lambda: defaultdict(float))
    seen = defaultdict(set)
    unknown = set()
    a = start
    while a <= end:
        b = min(end, (a.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1))
        q = urllib.parse.urlencode({"value": "16", "fromDate": a.isoformat(), "toDate": b.isoformat(), "tpcValue": "1"})
        try:
            body = get(f"{EMC}/api/sitecore/DataSync/DataDownload?{q}", headers={"Referer": EMC + "/nems-prices"})
        except Exception as e:  # noqa
            note(f"  Singapore {a:%Y-%m}: {type(e).__name__} {e}")
            body = b""
        text = body.decode("utf-8-sig", "replace")
        if text.lstrip().startswith('"'):
            for r in csv.DictReader(io.StringIO(text)):
                try:
                    d = datetime.strptime(r["DATE"], "%d-%b-%Y").date().isoformat()
                    t = SG_TYPE.get(r["FACILITY TYPE"].strip())
                    v = float(r["GROSS INJECTION (MWh)"])
                except (KeyError, ValueError):
                    continue
                if not t:
                    unknown.add(r.get("FACILITY TYPE"))
                    continue
                out[d][t] += v
                seen[d].add(r.get("PERIOD"))
        a = b + timedelta(days=1)
        time.sleep(0.4)
    if unknown:
        note(f"  Singapore: facility types left out: {sorted(unknown)}")
    return {d: v for d, v in out.items() if len(seen[d]) >= 46}   # complete days only


# ---------------------------------------------------------------- NEM
def nem_fuel_of(fuel_primary, fuel_desc, tech_desc):
    f, d, t = (fuel_primary or "").lower(), (fuel_desc or "").lower(), (tech_desc or "").lower()
    if "battery" in f or "battery" in t or (d == "grid"):
        return "Battery"
    if "black coal" in d or "waste coal" in d:
        return "Gas" if "methane" in d or "gas" in d else "Black coal"
    if "brown coal" in d:
        return "Brown coal"
    if any(k in d for k in ("natural gas", "coal seam", "ethane", "methane")) and "landfill" not in d:
        return "Gas"
    if any(k in d for k in ("diesel", "kerosene", "fuel oil")):
        return "Oil"
    if "water" in d or "hydro" in f:
        return "Hydro"
    if "wind" in d or "wind" in f:
        return "Wind"
    if "solar" in d or "solar" in f:
        return "Solar (utility)"
    if any(k in d for k in ("landfill", "bagasse", "sewerage", "biogas", "biomass", "waste")) or "biomass" in f:
        return "Bioenergy"
    return "Other"


def nem_units():
    """{DUID: (region area, fuel)} for generating and bidirectional units, from AEMO's registration list."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(get(REG_LIST, timeout=180)), read_only=True)
    ws = wb["PU and Scheduled Loads"]
    rows = ws.iter_rows(values_only=True)
    hdr = [str(h).strip() if h else "" for h in next(rows)]
    ix = {h: i for i, h in enumerate(hdr)}
    out = {}
    for r in rows:
        duid, reg, kind = r[ix["DUID"]], r[ix["Region"]], str(r[ix["Dispatch Type"]] or "")
        if not duid or reg not in NEM_REGIONS or kind.strip() == "Load":
            continue
        fuel = nem_fuel_of(r[ix["Fuel Source - Primary"]], r[ix["Fuel Source - Descriptor"]], r[ix["Technology Type - Descriptor"]])
        if "pump" in str(r[ix["Technology Type - Descriptor"]] or "").lower():
            fuel = "Hydro"
        out[str(duid).strip()] = (NEM_REGIONS[reg], fuel)
    return out


def csv_rows(raw):
    for line in raw.decode("utf-8", "replace").splitlines():
        if line.startswith("D,"):
            yield line.split(",")


def nested(zb):
    """The CSV text of every member of a zip, unpacking zips inside it."""
    z = zipfile.ZipFile(io.BytesIO(zb))
    for n in z.namelist():
        raw = z.read(n)
        if n.lower().endswith(".zip"):
            yield from nested(raw)
        else:
            yield raw


def nem_listing(folder):
    t = get(f"{NEMWEB}{folder}").decode("utf-8", "replace")
    return re.findall(r'href="([^"]+\.zip)"', t, re.I)


def fetch_nem(start, end, store=None, roof_start=None):
    units = nem_units()
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    unknown = defaultdict(float)
    files = nem_listing("/Reports/Archive/Dispatch_SCADA/")
    have = {}
    for f in files:
        m = re.search(r"PUBLIC_DISPATCHSCADA_(\d{8})\.zip", f, re.I)
        if m:
            have[f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}"] = f
    for dd in sorted(have):
        if not (start.isoformat() <= dd <= end.isoformat()):
            continue
        zb = get(NEMWEB + have[dd], timeout=300)
        for raw in nested(zb):
            for c in csv_rows(raw):
                if len(c) < 7 or c[2] != "UNIT_SCADA":
                    continue
                try:
                    t = datetime.strptime(c[4].strip('"'), "%Y/%m/%d %H:%M:%S") - timedelta(minutes=5)
                    mw = float(c[6])
                except ValueError:
                    continue
                if mw <= 0:
                    continue
                duid = c[5]
                u = units.get(duid)
                if not u:
                    unknown[duid] += mw / 12
                    continue
                out[u[0]][t.date().isoformat()][u[1]] += mw / 12
        time.sleep(0.2)
    # rooftop solar: half-hourly MW per region, measurement first and satellite where measurement is missing
    roof = defaultdict(dict)   # (area, interval end) -> {type: MW}
    roof_late = defaultdict(float)
    rs = roof_start or start
    for folder in ("/Reports/Archive/ROOFTOP_PV/ACTUAL/",):   # weekly archive files; the current folder has one file per half-hour
        for f in nem_listing(folder):
            m = re.search(r"_(\d{8})(\d{6})?_?\d*\.zip", f.rsplit("/", 1)[-1])
            if not m:
                continue
            d0 = date(int(m.group(1)[:4]), int(m.group(1)[4:6]), int(m.group(1)[6:]))
            if d0 < rs - timedelta(days=8) or d0 > end + timedelta(days=1):
                continue
            try:
                zb = get(NEMWEB + f, timeout=300)
            except Exception as e:  # noqa
                note(f"  rooftop {f}: {e}")
                continue
            for raw in nested(zb):
                for c in csv_rows(raw):
                    if len(c) < 9 or c[1] != "ROOFTOP" or c[5] not in NEM_REGIONS:
                        continue
                    try:
                        roof[(NEM_REGIONS[c[5]], c[4].strip('"'))][c[8]] = float(c[6] or 0)
                    except ValueError:
                        continue
    for (area, ts), v in roof.items():
        mw = v.get("MEASUREMENT", v.get("SATELLITE"))
        if mw is None or mw <= 0:
            continue
        t = datetime.strptime(ts, "%Y/%m/%d %H:%M:%S") - timedelta(minutes=30)
        dd = t.date().isoformat()
        if area in out and dd in out[area]:   # only days with unit output, so a day's mix is complete
            out[area][dd]["Rooftop solar"] += mw / 2
        elif store is not None and dd in store.get(area, {}) and dd >= rs.isoformat():
            roof_late[(area, dd)] += mw / 2
    for (area, dd), mwh in roof_late.items():   # earlier days whose rooftop estimate has arrived since
        out[area][dd] = dict(store[area][dd]); out[area][dd]["Rooftop solar"] = mwh
    if unknown:
        top = sorted(unknown.items(), key=lambda kv: -kv[1])[:8]
        note(f"  NEM: {len(unknown)} units not in the registration list, left out (no region or fuel): "
             + ", ".join(f"{k} {v:,.0f} MWh" for k, v in top))
    return out


# ---------------------------------------------------------------- Western Australia
def wa_rows(raw):
    return csv.reader(io.StringIO(raw.decode("utf-8-sig", "replace")))


def wa_time(s):
    s = s.strip('"')
    for fmt in ("%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def fetch_wa(start, end):
    """Calendar days (AWST) from start to end; a day needs all 288 five-minute intervals of facility output."""
    out = defaultdict(lambda: defaultdict(float))
    seen = defaultdict(set)
    other = defaultdict(float)
    y, m = start.year, start.month
    if start.day == 1:   # the day's first eight hours are in the previous month's file
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    for yy, mm in months(date(y, m, 1), end):
        if (yy, mm) < (2023, 10):
            continue
        try:
            raw = get(f"{WA_DATA}facility-scada-csv/FacilityScada-{yy}-{mm:02d}.csv", timeout=300)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
        for r in wa_rows(raw):
            if len(r) < 3:
                continue
            t = wa_time(r[0])
            if t is None:
                continue
            dd = t.date()
            if dd < start or dd > end:
                continue
            try:
                mwh = float(r[2])
            except ValueError:
                continue
            k = dd.isoformat()
            seen[k].add(t)
            if mwh > 0:
                f = wa_fuel_of(r[1])
                out[k][f] += mwh
                if f == "Other":
                    other[r[1]] += mwh
        time.sleep(0.5)
    days = {k: dict(v) for k, v in out.items() if len(seen[k]) >= 288}
    # rooftop solar, 5-minute MW, yearly files on trading years
    roof, rseen = defaultdict(float), defaultdict(int)
    for yy in range(max(2023, start.year - (1 if start.month == 1 and start.day == 1 else 0)), end.year + 1):
        try:
            raw = get(f"{WA_DATA}estimated-dpv-csv/distributed-pv-new-{yy}.csv", timeout=300)
        except Exception as e:  # noqa
            note(f"  WA rooftop {yy}: {e}")
            continue
        for r in wa_rows(raw):
            if len(r) < 2:
                continue
            t = wa_time(r[0])
            if t is None or not (start <= t.date() <= end):
                continue
            try:
                mw = float(r[1])
            except ValueError:
                continue
            k = t.date().isoformat()
            roof[k] += max(mw, 0) / 12
            rseen[k] += 1
    for k in days:
        days[k]["Rooftop solar"] = roof[k] if rseen.get(k, 0) >= 288 else None
    if other:
        top = sorted(other.items(), key=lambda kv: -kv[1])[:8]
        note("  WA: facilities without a set fuel, counted as Other: " + ", ".join(f"{c} {v:,.0f} MWh" for c, v in top))
    return days


# ---------------------------------------------------------------- Japan
def jp_text(b):
    for enc in ("utf-8-sig", "cp932"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("cp932", "replace")


def jp_date(s):
    s = s.strip().strip('"')
    for fmt in ("%Y/%m/%d", "%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def jp_parse(raw, out, start, end):
    """One area file -> out[date][fuel] (MWh), plus out[date]['_n'] = half-hours seen. Returns the number of rows read."""
    import unicodedata
    # some files mix line endings (a bare CR mid-file in Kansai's 2026 months)
    rows = list(csv.reader(io.StringIO(jp_text(raw).replace("\r\n", "\n").replace("\r", "\n"))))
    hi = next((i for i, r in enumerate(rows[:8]) if any("エリア需要" in c for c in r)), None)
    if hi is None:
        raise ValueError("no header row with エリア需要")
    hdr = [unicodedata.normalize("NFKC", c).strip().strip('"') for c in rows[hi]]
    cols = [(i, JP_COL[h]) for i, h in enumerate(hdr) if h in JP_COL]
    di = 0
    ti = 1
    body = []
    for r in rows[hi + 1:]:
        if len(r) <= max(i for i, _ in cols):
            continue
        d = jp_date(r[di])
        if d is None:
            continue
        t = r[ti].strip().strip('"').split("～")[0].split("~")[0].strip()
        vals = [r[i].strip().strip('"').replace(",", "") for i, _ in cols]
        if not any(v not in ("", "-", "－") for v in vals):
            continue   # a slot still to come
        body.append((d, t, vals))
    # Kyushu labels each half-hour by its end (0:30 .. 24:00): shift those back half an hour
    ts_ = {t for _, t, _ in body}
    end_lab = bool(ts_ & {"24:00", "24:00:00"}) or (not ts_ & {"0:00", "00:00"} and bool(ts_ & {"0:30", "00:30"}))
    n = 0
    for d, t, vals in body:
        hh, mm = (int(x) for x in t.split(":")[:2])
        ts = datetime(d.year, d.month, d.day) + timedelta(hours=hh, minutes=mm) - (timedelta(minutes=30) if end_lab else timedelta(0))
        day = ts.date()
        if day < start or day > end:
            continue
        k = day.isoformat()
        rec = out.setdefault(k, defaultdict(float))
        rec["_n"] += 1
        for (i, f), v in zip(cols, vals):
            try:
                x = float(v) if v not in ("", "-", "－") else 0.0
            except ValueError:
                x = 0.0
            if f in JP_NET:
                x = max(x, 0.0)
            rec[f] += x * 0.5   # 30-minute average MW -> MWh
        n += 1
    return n


def jp_chubu_zip(year, cache):
    """Chubu's older months: yearly ZIPs (eria_jukyu_YYYY.zip) of monthly files."""
    if year not in cache:
        try:
            cache[year] = zipfile.ZipFile(io.BytesIO(get(f"https://powergrid.chuden.co.jp/denki_yoho_content_data/eria_jukyu_{year}.zip",
                                                         headers={"Referer": "https://powergrid.chuden.co.jp/denkiyoho/"})))
        except Exception as e:  # noqa
            note(f"  JP-CHB: eria_jukyu_{year}.zip: {e}")
            cache[year] = None
    return cache[year]


def jp_get(url, ref, timeout=90):
    """get() with a slower second try on 403/429 (a grid company's site may refuse a quick run of requests)."""
    try:
        return get(url, headers={"Referer": ref}, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code not in (403, 429):
            raise
        time.sleep(30)
        return get(url, headers={"Referer": ref}, timeout=timeout)


def fetch_jp(start, end, only=None):
    """Returns {area: {date: {fuel: MWh}}} for complete days (48 half-hours) from start to end."""
    start = max(start, JP_START)
    res = {}
    zips = {}
    for area, (code, name, url, ref) in JP_AREAS.items():
        if only and area not in only:
            continue
        out = {}
        try:
            if area == "JP-HKD":   # only yesterday's and today's file are kept (Japan's date can be a day ahead of ours)
                for d in (end - timedelta(days=2), end - timedelta(days=1), end, end + timedelta(days=1)):
                    if d < start:
                        continue
                    try:
                        jp_parse(get(f"https://denkiyoho.hepco.co.jp/area/data/{d:%Y%m%d}_hokkaido_jukyu.csv", headers={"Referer": ref}),
                                 out, d, d)
                    except urllib.error.HTTPError as e:
                        if e.code != 404:
                            raise
            else:
                nofile = []
                for y, m in months(start, end):
                    ym = f"{y}{m:02d}"
                    try:
                        raw = jp_get(url.format(ym=ym), ref)
                    except urllib.error.HTTPError as e:
                        if e.code != 404 or area != "JP-CHB":
                            note(f"  {area}: {ym}: {'no file yet' if e.code == 404 else e}")
                            if e.code == 404:
                                nofile.append((y, m))
                            continue
                        raw = None
                        for zy in (y, y - 1 if m < 4 else y + 1):   # calendar or fiscal year
                            z = jp_chubu_zip(zy, zips)
                            hit = [n_ for n_ in (z.namelist() if z else []) if ym in n_ and n_.lower().endswith(".csv")]
                            if hit:
                                raw = z.read(hit[0])
                                break
                        if raw is None:
                            note(f"  JP-CHB: no file for {ym}")
                            continue
                    try:
                        jp_parse(raw, out, start, end)
                    except Exception as e:  # noqa
                        note(f"  {area}: {ym}: unreadable ({type(e).__name__}: {e})")
                    time.sleep(1.0)
                if area == "JP-THK":
                    # Tohoku posts a month's file only after the month; until then, the daily real-time files (kept a short time)
                    # for the latest days and for any month without a file yet, newest first; stop after 3 days in a row are gone
                    want = {end + timedelta(days=1)} | {end - timedelta(days=i) for i in range(3)}
                    for y, m in nofile:
                        d = date(y, m, 1)
                        while d.month == m and d <= end:
                            want.add(d)
                            d += timedelta(days=1)
                    gone = 0
                    for d in sorted(want, reverse=True):
                        k = d.isoformat()
                        if d < start or out.get(k, {}).get("_n", 0) >= 48:
                            continue
                        try:
                            tmp = {}
                            jp_parse(get(f"https://setsuden.nw.tohoku-epco.co.jp/common/demand/realtime_jukyu/realtime_jukyu_{d:%Y%m%d}_02.csv",
                                         headers={"Referer": ref}), tmp, d, d)
                            gone = 0
                            if tmp.get(k, {}).get("_n", 0) >= 48:
                                out[k] = tmp[k]
                        except urllib.error.HTTPError as e:
                            if e.code != 404:
                                note(f"  JP-THK: real-time file {d}: {e}")
                            elif d < end:
                                gone += 1
                                if gone >= 3:
                                    break
                        time.sleep(0.5)
        except Exception as e:  # noqa
            note(f"  {area}: FAILED ({type(e).__name__}: {e})")
            continue
        days = {}
        short = []
        for k, rec in out.items():
            if rec.get("_n", 0) >= 48:
                days[k] = {f: v for f, v in rec.items() if f != "_n"}
            else:
                short.append(k)
        res[area] = days
        if short and len(short) > 1:
            note(f"  {area}: {len(short)} incomplete day(s) left out (e.g. {sorted(short)[:3]})")
    return res


# ---------------------------------------------------------------- store
def load(path=OUT):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        ds = json.load(f)
    out = {}
    for area, a in ds.get("areas", {}).items():
        out[area] = {d: {f: v for f, v in zip(a["fuels"], vals) if v is not None} for d, vals in a["days"].items()}
    return out


def save(store, fetched):
    areas = {}
    for area, meta in AREAS.items():
        days = store.get(area, {})
        fuels = list(meta["fuels"])
        for d in days.values():
            for f in d:
                if f not in fuels:
                    fuels.append(f)
        areas[area] = {k: v for k, v in meta.items() if k != "fuels"}
        areas[area]["fuels"] = fuels
        areas[area]["unit"] = "MWh per day"
        areas[area]["days"] = {d: [round(days[d][f], 1) if f in days[d] and days[d][f] is not None else (None if f == "Rooftop solar" else 0.0)
                                   for f in fuels] for d in sorted(days)}
        if days:
            areas[area]["first"], areas[area]["last"] = min(days), max(days)
    ds = {"about": "Daily generation (MWh) by fuel or plant type per area and local day. Built by scripts/fetch_apac_gen.py.",
          "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "fetched": fetched, "areas": areas}
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ds, f, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, OUT)


def fetched_of(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("fetched", {})
    except FileNotFoundError:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start")
    ap.add_argument("--areas", default="NZ,SG,NEM,WA,JP")
    ap.add_argument("--merge", help="overlay this file's days for --areas onto the stored file, fetching nothing")
    a = ap.parse_args()
    areas = [x.strip() for x in a.areas.split(",") if x.strip()]
    store, fetched = load(), fetched_of(OUT)
    if a.merge:
        new = load(a.merge)
        nf = fetched_of(a.merge)
        for area in [x for x in AREAS if x in areas or (x.startswith("NEM-") and "NEM" in areas) or (x.startswith("JP-") and "JP" in areas)]:
            store.setdefault(area, {}).update(new.get(area, {}))
            if area in nf:
                fetched[area] = nf[area]
        save(store, fetched)
        print("merged", areas)
        return
    today = datetime.now(ZoneInfo("Europe/Helsinki")).date()
    for area in areas:
        start = date.fromisoformat(a.start) if a.start else {"NZ": (today.replace(day=1) - timedelta(days=75)).replace(day=1),
                                                             "SG": today - timedelta(days=45), "NEM": today - timedelta(days=5),
                                                             "WA": today - timedelta(days=6),
                                                             "JP": (today.replace(day=1) - timedelta(days=1)).replace(day=1)}[area.split("-")[0]]
        t0 = time.time()
        try:
            got = (fetch_nem(start, today, store, None if a.start else today - timedelta(days=21)) if area == "NEM"
                   else fetch_jp(start, today, None if area == "JP" else [area]) if area.startswith("JP")
                   else {"NZ": fetch_nz, "SG": fetch_sg, "WA": fetch_wa}[area](start, today))
        except Exception as e:  # noqa
            note(f"{area}: FAILED ({type(e).__name__}: {e}); stored days unchanged")
            continue
        parts = got.items() if area == "NEM" or area.startswith("JP") else [(area, got)]
        for sub, days_ in parts:
            for d, v in days_.items():
                store.setdefault(sub, {})[d] = dict(v)
            days = sorted(days_)
            note(f"{sub}: {len(days)} days ({days[0] if days else '-'} to {days[-1] if days else '-'}) in {time.time() - t0:.0f}s")
            if days:
                fetched[sub] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    save(store, fetched)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### Asia-Pacific generation\n\n" + "\n".join(f"- {s}" for s in SUMMARY) + "\n")


if __name__ == "__main__":
    main()

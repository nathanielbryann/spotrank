"""Asia-Pacific spot prices for the Asia-Pacific Spot Price Daily: site/data/apac_prices.json.

One daily baseload price per zone and delivery day (local calendar day, local currency), plus the day's
lowest and highest interval price and the share of intervals below zero. Sources (all public):

- Japan, JEPX day-ahead (spot) market: system price and the nine area prices, 48 half-hours, JPY/kWh.
  Fiscal-year CSV from jepx.jp (the site's own download). Day-ahead, so today and tomorrow are known too.
- Australia, AEMO NEM: regional reference price (RRP) of QLD, NSW, VIC, SA and TAS, 5-minute intervals,
  AUD/MWh, from AEMO's aggregated price and demand files (one CSV per region and month). Market time
  (AEST, UTC+10, no daylight saving); an interval belongs to the day it starts in.
- Australia, AEMO WEM (Western Australia): Reference Trading Price, 30-minute trading intervals, AUD/MWh,
  from AEMO's WA market data site (one CSV per year, from the 1 Oct 2023 market reform).
- New Zealand, Electricity Authority: final (or interim, not yet final) energy prices by trading period
  at two reference nodes, Otahuhu OTA2201 (North Island) and Benmore BEN2201 (South Island), NZD/MWh,
  from the Authority's public dataset storage (CC BY 4.0); plus the day's average over all nodes (extra NZ_all),
  the national figure the Authority quotes in its weekly market monitoring reports.
- Singapore, EMC (NEMS): Uniform Singapore Energy Price (USEP), 48 half-hours, SGD/MWh. Final prices come
  six business days after the trading day; until then the day uses EMC's real-time (provisional) prices.
- India, IEX day-ahead market: market clearing price, 96 fifteen-minute blocks, INR/MWh, read in a browser from IEX's
  public market snapshot page (no data file is offered); IEX has about 99% of India's day-ahead volume. A month
  per page view for history, the last 31 days in the daily run. Personal, non-commercial use, attributed to IEX.
- ECB euro reference rates for JPY, AUD, NZD, SGD and INR (conversion is done by the issue builder).

    python scripts/fetch_apac.py                       # recent days for every market (the daily run)
    python scripts/fetch_apac.py --from 2022-01-01     # backfill
    python scripts/fetch_apac.py --markets NEMS,JEPX   # some markets only

A market that fails leaves its stored days alone; the run summary says what happened.
"""
import argparse
import csv
import gzip
import io
import json
import os
import re
import statistics as st
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "apac_prices.json")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36 (spotrank apac daily; github.com/nathanielbryann/spotrank)")

ZONES = [
    # id, name, short label, market, currency, unit as published, country
    ("JP-SYS", "Japan system price", "Japan (system)", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-HKD", "Hokkaido", "Hokkaido", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-THK", "Tohoku", "Tohoku", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-TKY", "Tokyo", "Tokyo", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-CHB", "Chubu", "Chubu", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-HKR", "Hokuriku", "Hokuriku", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-KNS", "Kansai", "Kansai", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-CGK", "Chugoku", "Chugoku", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-SKK", "Shikoku", "Shikoku", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("JP-KYS", "Kyushu", "Kyushu", "JEPX", "JPY", "JPY/kWh", "JP"),
    ("AU-QLD", "Queensland", "QLD", "NEM", "AUD", "AUD/MWh", "AU"),
    ("AU-NSW", "New South Wales", "NSW", "NEM", "AUD", "AUD/MWh", "AU"),
    ("AU-VIC", "Victoria", "VIC", "NEM", "AUD", "AUD/MWh", "AU"),
    ("AU-SA", "South Australia", "SA", "NEM", "AUD", "AUD/MWh", "AU"),
    ("AU-TAS", "Tasmania", "TAS", "NEM", "AUD", "AUD/MWh", "AU"),
    ("AU-WA", "Western Australia", "WA", "WEM", "AUD", "AUD/MWh", "AU"),
    ("NZ-NI", "North Island (Otahuhu)", "NZ North", "NZEM", "NZD", "NZD/MWh", "NZ"),
    ("NZ-SI", "South Island (Benmore)", "NZ South", "NZEM", "NZD", "NZD/MWh", "NZ"),
    ("SG", "Singapore (USEP)", "Singapore", "NEMS", "SGD", "SGD/MWh", "SG"),
    ("IN", "India (IEX day-ahead)", "India", "IEX", "INR", "INR/MWh", "IN"),
    ("CN-GD", "Guangdong (day-ahead)", "Guangdong", "GDPX", "CNY", "CNY/MWh", "CN"),
    ("KR", "South Korea (mainland SMP)", "Korea", "KPX", "KRW", "KRW/MWh", "KR"),
    ("KR-JJ", "Jeju (SMP)", "Jeju", "KPX", "KRW", "KRW/MWh", "KR"),
    ("MY", "Peninsular Malaysia (SMP)", "Malaysia", "SBMY", "MYR", "MYR/MWh", "MY"),
    ("PH-LUZ", "Luzon", "Luzon", "WESM", "PHP", "PHP/MWh", "PH"),
    ("PH-VIS", "Visayas", "Visayas", "WESM", "PHP", "PHP/MWh", "PH"),
    ("PH-MIN", "Mindanao", "Mindanao", "WESM", "PHP", "PHP/MWh", "PH"),
    ("PH-SYS", "Philippines (system)", "Philippines", "WESM", "PHP", "PHP/MWh", "PH"),
]
ZID = [z[0] for z in ZONES]
MARKETS = {
    "JEPX": {"name": "JEPX day-ahead market (Japan)", "tz": "Asia/Tokyo", "kind": "day-ahead auction",
             "interval": "30 min", "source": "Japan Electric Power Exchange (JEPX), jepx.jp",
             "url": "https://www.jepx.jp/electricpower/market-data/spot/"},
    "NEM": {"name": "National Electricity Market (eastern Australia)", "tz": "Etc/GMT-10", "kind": "real-time",
            "interval": "5 min", "source": "AEMO aggregated price and demand data",
            "url": "https://aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/aggregated-data"},
    "WEM": {"name": "Wholesale Electricity Market (Western Australia)", "tz": "Australia/Perth", "kind": "real-time",
            "interval": "30 min", "source": "AEMO WA market data, Reference Trading Price",
            "url": "https://data.wa.aemo.com.au/"},
    "NZEM": {"name": "New Zealand wholesale market", "tz": "Pacific/Auckland", "kind": "real-time",
             "interval": "30 min", "source": "Electricity Authority, final and interim energy prices (CC BY 4.0)",
             "url": "https://www.ea.govt.nz/data-and-insights/datasets/wholesale/dispatch-and-pricing/final-energy-prices/"},
    "NEMS": {"name": "National Electricity Market of Singapore", "tz": "Asia/Singapore", "kind": "real-time",
             "interval": "30 min", "source": "Energy Market Company (EMC), NEMS prices",
             "url": "https://www.nems.emcsg.com/nems-prices"},
    "IEX": {"name": "IEX day-ahead market (India)", "tz": "Asia/Kolkata", "kind": "day-ahead auction",
            "interval": "15 min", "source": "Indian Energy Exchange (IEX), day-ahead market snapshot, market clearing price; data courtesy of IEX",
            "url": "https://www.iexindia.com/market-data/day-ahead-market/market-snapshot"},
    "GDPX": {"name": "Guangdong spot market (China)", "tz": "Asia/Shanghai", "kind": "day-ahead auction",
             "interval": "daily", "source": "Guangdong Power Exchange (广东电力交易中心), generator-side day-ahead weighted "
             "average, high and low per day, as compiled from the exchange's daily reports and website disclosure by the "
             "MEVR x Benmo Energy dashboard",
             "url": "https://mevr.com.cn/gd/"},
    "KPX": {"name": "Korean cost-based pool (system marginal price)", "tz": "Asia/Seoul", "kind": "day-ahead",
            "interval": "hourly", "source": "Korea Power Exchange (KPX), system marginal price (SMP), mainland and Jeju, "
            "from EPSIS and kpx.or.kr", "url": "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202"},
    "SBMY": {"name": "Single Buyer market (Peninsular Malaysia)", "tz": "Asia/Kuala_Lumpur", "kind": "system marginal price",
             "interval": "30 min", "source": "Single Buyer (Malaysia), half-hourly actual and forecast system marginal price (SMP)",
             "url": "https://singlebuyer.com.my/market/market-data/system-marginal-price"},
    "WESM": {"name": "Wholesale Electricity Spot Market (Philippines)", "tz": "Asia/Manila", "kind": "real-time",
             "interval": "5 min", "source": "Independent Electricity Market Operator of the Philippines (IEMOP), load-weighted "
             "average prices, original (interim) and final", "url": "https://www.iemop.ph/market-data/load-weighted-average-prices-final/"},
}
NEM_REGIONS = {"QLD1": "AU-QLD", "NSW1": "AU-NSW", "VIC1": "AU-VIC", "SA1": "AU-SA", "TAS1": "AU-TAS"}
NZ_NODES = {"OTA2201": "NZ-NI", "BEN2201": "NZ-SI"}
JP_COLS = {5: "JP-SYS", 6: "JP-HKD", 7: "JP-THK", 8: "JP-TKY", 9: "JP-CHB", 10: "JP-HKR", 11: "JP-KNS",
           12: "JP-CGK", 13: "JP-SKK", 14: "JP-KYS"}
WEM_FROM = date(2023, 10, 1)   # Reference Trading Price starts with the market reform
NZ_BLOB = "https://emidatasets.blob.core.windows.net/publicdata"
NZ_PREFIX = "Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/"
EMC = "https://www.nems.emcsg.com"
ECB = "https://data-api.ecb.europa.eu/service/data/EXR/D.JPY+AUD+NZD+SGD+INR+CNY+KRW+MYR+PHP.EUR.SP00.A"
IEX_PAGE = "https://www.iexindia.com/market-data/day-ahead-market/market-snapshot"
IEX_FROM = date(2022, 4, 1)   # 15-minute blocks from this delivery day
MEVR_GD = "https://mevr.com.cn/gd/"
EPSIS_SMP = "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202"
EPSIS_SMP_DATA = "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShd.ajax"
KPX_SMP = {"land": "https://new.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc",
           "jeju": "https://new.kpx.or.kr/smpJeju.es?mid=a10606080200&device=pc"}
KR_FROM = date(2022, 1, 1)
SBMY_API = "https://singlebuyer.com.my/api/v1/smp/actual-forecast"
SBMY_FROM = date(2019, 1, 1)
IEMOP_DATA = "https://www.iemop.ph/wp-content/uploads/downloads/data/"
PH_REGIONS = {"CLUZ": "PH-LUZ", "CVIS": "PH-VIS", "CMIN": "PH-MIN", "SYSTEM": "PH-SYS"}
SUMMARY = []


def note(msg):
    print(msg, flush=True)
    SUMMARY.append(msg)


def get(url, data=None, headers=None, timeout=90, tries=3):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return r.status, body
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 400):
                raise
            last = e
        except Exception as e:  # noqa
            last = e
        time.sleep(3 * (i + 1))
    raise last


def day_stats(values):
    """(mean, min, max, share below zero) of a day's interval prices."""
    return (round(st.fmean(values), 4), round(min(values), 2), round(max(values), 2),
            round(sum(v < 0 for v in values) / len(values), 4))


# ---------------------------------------------------------------- JEPX
def fiscal_year(d):
    return d.year if d.month >= 4 else d.year - 1


def fetch_jepx(start, end):
    page = "https://www.jepx.jp/electricpower/market-data/spot/"
    out = {}
    for fy in range(fiscal_year(start), fiscal_year(end) + 1):
        name = f"spot_summary_{fy}.csv"
        body = None
        for how in ("post", "excel"):
            try:
                if how == "post":
                    _, body = get("https://www.jepx.jp/_download.php", data={"dir": "spot_summary", "file": name},
                                  headers={"Referer": page, "Origin": "https://www.jepx.jp"})
                else:
                    _, body = get(f"https://www.jepx.jp/market/excel/spot_{fy}.csv", headers={"Referer": page})
                if len(body) > 1000:
                    break
            except Exception as e:  # noqa
                note(f"  JEPX FY{fy} ({how}): {type(e).__name__} {e}")
                body = None
        if not body:
            continue
        text = body.decode("cp932", "replace")
        per = defaultdict(lambda: defaultdict(list))
        for row in csv.reader(io.StringIO(text)):
            if not row or not re.match(r"\d{4}/\d{2}/\d{2}$", row[0]):
                continue
            d = row[0].replace("/", "-")
            for col, zid in JP_COLS.items():
                try:
                    per[d][zid].append(float(row[col]))
                except (ValueError, IndexError):
                    pass
        for d, zs in per.items():
            if not (start.isoformat() <= d <= end.isoformat()):
                continue
            for zid, vals in zs.items():
                if len(vals) == 48:
                    out.setdefault(d, {})[zid] = day_stats(vals)
    return out, {}


# ---------------------------------------------------------------- AEMO NEM
def months(start, end):
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def fetch_nem(start, end):
    out = {}
    for y, m in months(start, end):
        for reg, zid in NEM_REGIONS.items():
            url = f"https://aemo.com.au/aemo/data/nem/priceanddemand/PRICE_AND_DEMAND_{y}{m:02d}_{reg}.csv"
            try:
                _, body = get(url)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    continue
                raise
            per = defaultdict(list)
            step = None
            for row in csv.DictReader(io.StringIO(body.decode("utf-8", "replace"))):
                try:
                    t = datetime.strptime(row["SETTLEMENTDATE"], "%Y/%m/%d %H:%M:%S")
                    v = float(row["RRP"])
                except (KeyError, ValueError):
                    continue
                per[t].append(v)
            times = sorted(per)
            if len(times) > 1:
                step = min(b - a for a, b in zip(times, times[1:]))
            if not step:
                continue
            byday = defaultdict(list)
            for t in times:   # SETTLEMENTDATE is the end of the interval
                byday[(t - step).date()].append(per[t][-1])
            need = int(timedelta(days=1) / step)
            for d, vals in byday.items():
                if start <= d <= end and len(vals) >= need:
                    out.setdefault(d.isoformat(), {})[zid] = day_stats(vals)
        time.sleep(0.3)
    return out, {}


# ---------------------------------------------------------------- AEMO WEM
def fetch_wem(start, end):
    out = {}
    start = max(start, WEM_FROM)
    if start > end:
        return out, {}
    for y in range(start.year, end.year + 1):
        url = ("https://data.wa.aemo.com.au/public/public-data/datafiles/reference-trading-price-csv/"
               f"ReferenceTradingPrice-{y}.csv")
        try:
            _, body = get(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
        per = defaultdict(dict)
        for row in csv.DictReader(io.StringIO(body.decode("utf-8-sig", "replace"))):
            try:
                t = datetime.strptime(row["Trading Interval"], "%d/%m/%Y %H:%M:%S")
                v = float(row["Reference Trading Price"])
            except (KeyError, ValueError):
                continue
            per[t.date()][t] = v   # Trading Interval is the start of the interval
        for d, vals in per.items():
            if start <= d <= end and len(vals) >= 48:
                out.setdefault(d.isoformat(), {})["AU-WA"] = day_stats(list(vals.values()))
    return out, {}


# ---------------------------------------------------------------- New Zealand
def nz_list():
    names, marker = [], ""
    for _ in range(50):
        u = (f"{NZ_BLOB}?restype=container&comp=list&prefix={urllib.parse.quote(NZ_PREFIX)}&maxresults=5000"
             + (f"&marker={urllib.parse.quote(marker)}" if marker else ""))
        _, body = get(u)
        t = body.decode("utf-8", "replace")
        names += re.findall(r"<Name>([^<]+)</Name>", t)
        m = re.search(r"<NextMarker>([^<]*)</NextMarker>", t)
        marker = m.group(1) if m else ""
        if not marker:
            break
    return names


def nz_parse(body, start, end, status, out, statuses, extra):
    """The two reference nodes' days, and the day's average over every node and trading period (the
    Authority's "average wholesale spot price across all nodes"), kept as extra NZ_all."""
    a, b = start.isoformat(), end.isoformat()
    per = defaultdict(lambda: defaultdict(dict))
    tot = defaultdict(lambda: [0.0, 0])
    for line in body.decode("utf-8", "replace").splitlines()[1:]:
        p = line.split(",")
        if len(p) < 4 or not (a <= p[0] <= b):
            continue
        try:
            v = float(p[3])
        except ValueError:
            continue
        t = tot[p[0]]
        t[0] += v
        t[1] += 1
        if p[2] in NZ_NODES:
            per[p[0]][NZ_NODES[p[2]]][int(p[1])] = v
    for d, zs in per.items():
        full = {zid: vals for zid, vals in zs.items() if len(vals) >= 46}
        for zid, vals in full.items():
            out.setdefault(d, {})[zid] = day_stats(list(vals.values()))
        if full:
            if status:
                statuses.setdefault(d, {})["NZEM"] = status
            else:
                statuses.setdefault(d, {}).pop("NZEM", None)
        if len(full) == len(NZ_NODES) and tot[d][1]:
            extra.setdefault(d, {})["NZ_all"] = round(tot[d][0] / tot[d][1], 4)


def fetch_nz(start, end):
    out, statuses, extra = {}, {}, {}
    names = nz_list()
    daily = {}
    for n in names:
        m = re.search(r"/(\d{8})_FinalEnergyPrices(_I)?\.csv$", n)
        if m:
            d = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}"
            # a final file wins over an interim one for the same day
            if d not in daily or not m.group(2):
                daily[d] = (n, "interim" if m.group(2) else None)
    monthly = {}
    for n in names:
        m = re.search(r"/ByMonth/(\d{6})_FinalEnergyPrices(_incomplete)?\.csv$", n)
        if m:
            monthly[m.group(1)] = n
    first_daily = min(daily) if daily else "9999"
    for y, mo in months(start, end):
        key = f"{y}{mo:02d}"
        month_start = date(y, mo, 1)
        if month_start.isoformat() >= first_daily:
            continue
        n = monthly.get(key)
        if not n:
            note(f"  NZ: no monthly file for {key}")
            continue
        _, body = get(f"{NZ_BLOB}/{urllib.parse.quote(n)}", timeout=300)
        nz_parse(body, start, end, None, out, statuses, extra)
    for d, (n, status) in sorted(daily.items()):
        if start.isoformat() <= d <= end.isoformat() and d not in out:
            _, body = get(f"{NZ_BLOB}/{urllib.parse.quote(n)}")
            nz_parse(body, start, end, status, out, statuses, extra)
    # days the daily files cover but the loop above skipped because a monthly file already had them
    return out, statuses, extra


# ---------------------------------------------------------------- Singapore
def emc_rows(params):
    _, body = get(f"{EMC}/api/sitecore/DataSync/DataDownload?" + urllib.parse.urlencode(params),
                  headers={"Referer": EMC + "/nems-prices"}, timeout=120)
    text = body.decode("utf-8-sig", "replace")
    if not text.lstrip().startswith('"'):
        return []
    return list(csv.DictReader(io.StringIO(text)))


def emc_day(s):
    return datetime.strptime(s, "%d-%b-%Y").date().isoformat()


def fetch_sg(start, end):
    out, statuses, extra = {}, {}, {}
    # final prices, in chunks of up to 31 days
    a = start
    while a <= end:
        b = min(end, a + timedelta(days=30))
        try:
            rows = emc_rows({"value": "1", "fromDate": a.isoformat(), "toDate": b.isoformat(), "tpcValue": "1"})
        except Exception as e:  # noqa
            note(f"  Singapore final {a}..{b}: {type(e).__name__} {e}")
            rows = []
        per, tpc = defaultdict(dict), defaultdict(int)
        for r in rows:
            try:
                d = emc_day(r["DATE"])
                per[d][int(r["PERIOD"])] = float(r["USEP ($/MWh)"])
                tpc[d] += (r.get("TPC Applied", "").strip().lower() == "yes")
            except (KeyError, ValueError):
                continue
        for d, vals in per.items():
            if len(vals) == 48:
                out.setdefault(d, {})["SG"] = day_stats(list(vals.values()))
                statuses.setdefault(d, {}).pop("NEMS", None)
                extra.setdefault(d, {})["SG_tpc"] = tpc[d]
        a = b + timedelta(days=1)
        time.sleep(0.5)
    # recent days without final prices: EMC's real-time (provisional) prices, one day per request
    last = min(end, datetime.now(ZoneInfo("Asia/Singapore")).date() - timedelta(days=1))
    d = max(start, last - timedelta(days=12))
    while d <= last:
        if d.isoformat() not in out:
            try:
                rows = emc_rows({"value": "10", "fromDate": d.isoformat(), "toDate": d.isoformat(), "tpcValue": "1"})
            except Exception as e:  # noqa
                note(f"  Singapore real-time {d}: {type(e).__name__} {e}")
                rows = []
            per, tpc = {}, 0
            for r in rows:
                try:
                    if emc_day(r["Date"]) != d.isoformat():
                        continue
                    per[r["Period"]] = float(r["USEP ($/MWh)"])
                    tpc += (r.get("TPC Applied", "").strip().lower() == "yes")
                except (KeyError, ValueError):
                    continue
            if len(per) == 48:
                out.setdefault(d.isoformat(), {})["SG"] = day_stats(list(per.values()))
                statuses.setdefault(d.isoformat(), {})["NEMS"] = "provisional"
                extra.setdefault(d.isoformat(), {})["SG_tpc"] = tpc
            elif rows:
                note(f"  Singapore real-time {d}: {len(per)} of 48 periods, not used")
        d += timedelta(days=1)
    return out, statuses, extra


# ---------------------------------------------------------------- IEX (India)
def iex_rows(pg):
    """{day: [96 MCP values]} from the snapshot table on the page. The first row of a day carries the date
    (DD-MM-YYYY) and the hour; the rest of its rows carry only the block; summary rows (Min/Max/Avg) are skipped."""
    out, cur = defaultdict(list), None
    for tr in pg.locator("table tbody tr").all():
        cells = [c.strip() for c in tr.locator("td").all_inner_texts()]
        if not cells:
            continue
        if re.fullmatch(r"\d{2}-\d{2}-\d{4}", cells[0]):
            if not re.search(r"\d{2}:\d{2}\s*-\s*\d{2}:\d{2}", " ".join(cells[1:3])):
                continue   # a summary row
            cur = f"{cells[0][6:10]}-{cells[0][3:5]}-{cells[0][0:2]}"
        if cur is None or not any(re.fullmatch(r"\d{2}:\d{2}\s*-\s*\d{2}:\d{2}", c) for c in cells[:3]):
            continue
        try:
            out[cur].append(float(cells[-1].replace(",", "")))
        except ValueError:
            pass
    return out


def iex_all_pages(pg):
    """The table shows one delivery day per page: read each page, then the next, until the last."""
    out = {}
    for _ in range(40):
        for d, v in iex_rows(pg).items():
            out[d] = v
        nxt = pg.locator("button[aria-label='Go to next page']")
        if not nxt.count() or nxt.first.is_disabled():
            break
        nxt.first.click()
        pg.wait_for_timeout(700)
    return out


def iex_choose(pg, option, start=None, end=None):
    """Pick a delivery period on the page (Yesterday, Last 31 Days, or -Select Range- with two dates) and update."""
    pg.locator(".MuiSelect-select").nth(1).wait_for(timeout=60000)
    pg.locator(".MuiSelect-select").nth(1).click()
    pg.get_by_role("option", name=option, exact=True).click()
    pg.wait_for_timeout(800)
    if start:
        boxes = pg.locator("input[placeholder*='DD'], input[placeholder*='dd']")
        for i, d in enumerate((start, end)):
            b = boxes.nth(i)
            b.click()
            b.press("Control+a")
            b.type(d.strftime("%d%m%Y"), delay=40)
        pg.wait_for_timeout(500)
    pg.get_by_text("Update Report", exact=True).first.click()
    pg.wait_for_load_state("networkidle", timeout=60000)
    pg.wait_for_timeout(2500)


def fetch_iex(start, end):
    """IEX day-ahead market clearing price (INR/MWh), 96 blocks a day, read from IEX's public market snapshot page
    in a browser (IEX offers no data file). One page view per request; the history goes a month at a time."""
    from playwright.sync_api import sync_playwright
    start, end = max(start, IEX_FROM), min(end, datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1))
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000}).new_page()
        chunks = []
        a = start
        while a <= end:
            z = min(end, a + timedelta(days=30))
            chunks.append(("-Select Range-", a, z))
            a = z + timedelta(days=1)
        for opt, a, z in chunks:
            try:   # a fresh page each time: the table keeps its page number from the last request
                pg.goto(IEX_PAGE, wait_until="networkidle", timeout=90000)
                pg.wait_for_timeout(3000)
                iex_choose(pg, opt, a, z)
                got = iex_all_pages(pg)
            except Exception as e:  # noqa
                note(f"  IEX {opt} {a or ''}–{z or ''}: {type(e).__name__} {str(e)[:120]}")
                continue
            n = 0
            for d, v in got.items():
                if start.isoformat() <= d <= end.isoformat() and len(v) == 96:
                    out.setdefault(d, {})["IN"] = day_stats(v)
                    n += 1
                elif len(v) != 96:
                    note(f"  IEX {d}: {len(v)} blocks, not used")
            print(f"IEX {opt} {a or ''} {z or ''}: {n} days", flush=True)
            time.sleep(4)
        b.close()
    return out, {}


# ---------------------------------------------------------------- Guangdong (MEVR)
def fetch_gd(start, end):
    """Guangdong spot market, generator-side day-ahead weighted average with the day's high and low (CNY/MWh), plus
    the real-time average. The exchange's own sites can't be reached from GitHub; the MEVR dashboard republishes its
    daily figures (from the exchange's daily reports and website disclosure) as one public page with all days built in.
    Days MEVR still marks as draft (草稿) are flagged 'draft'."""
    _, body = get(MEVR_GD, timeout=120)
    html_ = body.decode("utf-8", "replace")
    i = html_.find("const STRUCTURED")
    if i < 0:
        raise RuntimeError("MEVR page: no STRUCTURED data block")
    j = html_.find("=", i) + 1
    while html_[j] in " \n\t":
        j += 1
    data = json.JSONDecoder().raw_decode(html_, j)[0]
    out, status, extra = {}, {}, {}
    for d, v in data.items():
        if not (start.isoformat() <= d <= end.isoformat()):
            continue
        a = v.get("avg_dayahead_price")
        if not isinstance(a, (int, float)) or a <= 0:
            continue
        row = next((r for r in v.get("dayahead_price_rows") or [] if r.get("label") == "发电侧"), {}) or {}
        od = (v.get("official_disclosure") or {}).get("dayahead") or {}
        first = lambda *xs: next((x for x in xs if isinstance(x, (int, float))), None)  # noqa: E731
        hi = first(row.get("max_price"), od.get("generationSideDailyMaxPrice"), v.get("max_price"))
        lo = first(row.get("min_price"), od.get("generationSideDailyMinPrice"), v.get("min_price"))
        if hi is None or lo is None or not lo <= a <= hi:
            hi = lo = None
        neg = (0.0 if lo >= 0 else None) if lo is not None else None   # Guangdong's floor is 0; below-zero share unknown otherwise
        out.setdefault(d, {})["CN-GD"] = (round(a, 4), None if lo is None else round(lo, 2), None if hi is None else round(hi, 2), neg)
        rt = v.get("realtime_avg")
        if isinstance(rt, (int, float)) and rt > 0:
            extra.setdefault(d, {})["GD_rt"] = round(rt, 2)
        if v.get("status") == "草稿":
            status.setdefault(d, {})["GDPX"] = "draft"
    return out, status, extra


# ---------------------------------------------------------------- KPX (South Korea)
def kr_session():
    import http.cookiejar
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def fetch(url, data=None, referer=EPSIS_SMP):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": referer,
                                                              "X-Requested-With": "XMLHttpRequest"})
        for i in range(3):
            try:
                with op.open(req, timeout=120) as r:
                    return r.read().decode("utf-8", "replace")
            except Exception:  # noqa
                if i == 2:
                    raise
                time.sleep(4 * (i + 1))
    return fetch


def kr_hours(vals):
    """24 hourly SMPs (KRW/kWh, hour ending 1..24) -> KRW/MWh, skipping blanks."""
    out = []
    for v in vals[:24]:
        try:
            out.append(float(v) * 1000)
        except (TypeError, ValueError):
            pass
    return out


def fetch_kr(start, end):
    """South Korea's system marginal price (SMP), mainland and Jeju, hourly, KRW/kWh as published (stored per MWh).
    History from EPSIS (KPX's statistics portal: the page's own table call, a year at a time); the last week and
    tomorrow's day-ahead SMP from the tables on kpx.or.kr, which come first when both have a day."""
    fetch = kr_session()
    start = max(start, KR_FROM)
    hours = {"KR": {}, "KR-JJ": {}}
    for kind, zid in (("land", "KR"), ("jeju", "KR-JJ")):
        y0 = start
        while y0 <= end:
            y1 = min(end, date(y0.year, 12, 31))
            fetch(EPSIS_SMP)
            t = fetch(EPSIS_SMP_DATA, urllib.parse.urlencode({
                "beginDate": y0.strftime("%Y%m%d"), "endDate": y1.strftime("%Y%m%d"), "selYear": "", "selMonth": "",
                "selKind": kind, "locale": ""}).encode())
            for m in re.finditer(r'((?:\s*c\d+ = textFormmat\("[^"]*",count\);)+)\s*gridData\.push\(\{"Date":"([^"]+)"', t):
                d = m.group(2).replace("/", "-")
                h = kr_hours(re.findall(r'textFormmat\("([^"]*)"', m.group(1)))
                if len(h) == 24:
                    hours[zid][d] = h
            y0 = y1 + timedelta(days=1)
        if end >= date.today() - timedelta(days=8):
            try:
                html_ = fetch(KPX_SMP[kind], referer="https://new.kpx.or.kr/")
                i = html_.find("<table")
                tab = html_[i:html_.find("</table>", i)]
                trs = [[re.sub(r"<[^>]+>|&nbsp;", " ", c).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
                       for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tab, re.S)]
                head = next(r for r in trs if any(re.match(r"\d{1,2}\.\d{1,2}", c) for c in r))
                today = datetime.now(ZoneInfo("Asia/Seoul")).date()
                cols = []
                for c in head[1:]:
                    mm = re.match(r"(\d{1,2})\.(\d{1,2})", c)
                    if not mm:
                        cols.append(None)
                        continue
                    dd = date(today.year, int(mm.group(1)), int(mm.group(2)))
                    if dd > today + timedelta(days=40):
                        dd = dd.replace(year=today.year - 1)
                    elif dd < today - timedelta(days=300):
                        dd = dd.replace(year=today.year + 1)
                    cols.append(dd.isoformat())
                grid = {r[0]: r[1:] for r in trs if re.fullmatch(r"\d{1,2}h", r[0] or "")}
                for j, d in enumerate(cols):
                    if d is None:
                        continue
                    h = kr_hours([grid.get(f"{k}h", [None] * len(cols))[j] if j < len(grid.get(f"{k}h", [])) else None
                                  for k in range(1, 25)])
                    if len(h) == 24:
                        hours[zid][d] = h
            except Exception as e:  # noqa
                note(f"  KPX {kind} page: {type(e).__name__} {str(e)[:120]}")
    out = {}
    for zid, days in hours.items():
        for d, h in days.items():
            if start.isoformat() <= d <= end.isoformat():
                out.setdefault(d, {})[zid] = day_stats(h)
    return out, {}, {}


# ---------------------------------------------------------------- Single Buyer (Peninsular Malaysia)
def fetch_my(start, end):
    """Peninsular Malaysia's system marginal price, half-hourly, RM/kWh as published (stored per MWh), from the JSON feed
    behind Single Buyer's SMP chart. Actual SMP follows a few days late; until then the day carries Single Buyer's
    forecast SMP, flagged 'forecast', and the actual replaces it once published."""
    start = max(start, SBMY_FROM)
    act, fc = defaultdict(list), defaultdict(list)
    y0 = start
    while y0 <= end:
        y1 = min(end, date(y0.year, 12, 31))
        _, body = get(f"{SBMY_API}?startDate={y0.isoformat()}&endDate={(y1 + timedelta(days=1)).isoformat()}",
                      headers={"Referer": MARKETS["SBMY"]["url"], "Accept": "application/json"}, timeout=120)
        data = (json.loads(body).get("meta") or {}).get("data") or {}
        for key, into in (("actual", act), ("forecast", fc)):
            for p in data.get(key) or []:
                try:
                    into[p["t"][:10]].append(float(p["v"]) * 1000)
                except (KeyError, TypeError, ValueError):
                    pass
        y0 = y1 + timedelta(days=1)
    out, status = {}, {}
    for d in sorted(set(act) | set(fc)):
        if not (start.isoformat() <= d <= end.isoformat()):
            continue
        if len(act.get(d, [])) >= 46:
            out[d] = {"MY": day_stats(act[d])}
        elif len(fc.get(d, [])) >= 46:
            out[d] = {"MY": day_stats(fc[d])}
            status[d] = {"SBMY": "forecast"}
    return out, status, {}


# ---------------------------------------------------------------- IEMOP (Philippines)
def ph_day(kind, d):
    """One day's load-weighted average prices per region from IEMOP's daily CSV: {zone: [5-minute prices]}, or None."""
    name = (f"finallwap/final_lwap_{d:%Y%m%d}.csv" if kind == "final" else f"origlwap/original_lwap_{d:%Y%m%d}.csv")
    try:
        _, body = get(IEMOP_DATA + name, headers={"Referer": MARKETS["WESM"]["url"]}, timeout=60, tries=2)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    vals = defaultdict(list)
    for r in csv.DictReader(io.StringIO(body.decode("utf-8-sig", "replace"))):
        z = PH_REGIONS.get((r.get("REGION_NAME") or "").strip())
        try:
            if z:
                vals[z].append(float(r["LWAP"]))
        except (TypeError, ValueError, KeyError):
            pass
    return vals if vals else None


def fetch_ph(start, end):
    """Philippines WESM: load-weighted average price (LWAP) per region (Luzon, Visayas, Mindanao) and the whole system,
    5-minute intervals, PHP/MWh. IEMOP posts the original LWAP the same day and the final one about three weeks later;
    a day shows the final when it exists, else the original, flagged 'interim'. IEMOP keeps only about the last three
    months of files online, so the history starts there."""
    today = datetime.now(ZoneInfo("Asia/Manila")).date()
    end = min(end, today)
    out, status = {}, {}
    d = end
    while d >= start:
        got = ph_day("final", d) if d <= today - timedelta(days=10) else None
        st_ = None
        if not got:
            got, st_ = ph_day("original", d), "interim"
        if got:
            row = {z: day_stats(v) for z, v in got.items() if len(v) >= 285}
            if row:
                out[d.isoformat()] = row
                if st_:
                    status[d.isoformat()] = {"WESM": st_}
        d -= timedelta(days=1)
    return out, status, {}


# ---------------------------------------------------------------- ECB
def fetch_fx(start):
    _, body = get(f"{ECB}?startPeriod={start.isoformat()}&format=csvdata")
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"))))
    fx = defaultdict(dict)
    for r in rows:
        try:
            fx[r["TIME_PERIOD"]][r["CURRENCY"]] = float(r["OBS_VALUE"])
        except (KeyError, ValueError):
            pass
    return fx


# ---------------------------------------------------------------- store
def load(path=OUT):
    if not os.path.exists(path):
        return {}, {}, {}, {}
    with open(path, encoding="utf-8") as f:
        ds = json.load(f)
    idx = {z["id"]: i for i, z in enumerate(ds["zones"])}
    vals = {}
    for d, rec in ds["days"].items():
        for zid in ZID:
            i = idx.get(zid)
            if i is None or rec["a"][i] is None:
                continue
            vals.setdefault(d, {})[zid] = (rec["a"][i], rec["lo"][i], rec["hi"][i], rec["neg"][i])
    return vals, ds.get("status", {}), ds.get("extra", {}), ds.get("fx", {})


def save(vals, status, extra, fx, fetched):
    days = {}
    for d in sorted(vals):
        z = vals[d]
        rec = {k: [None] * len(ZID) for k in ("a", "lo", "hi", "neg")}
        for i, zid in enumerate(ZID):
            if zid in z:
                rec["a"][i], rec["lo"][i], rec["hi"][i], rec["neg"][i] = z[zid]
        days[d] = rec
    status = {d: s for d, s in sorted(status.items()) if s and d in vals}
    extra = {d: e for d, e in sorted(extra.items()) if e}
    ds = {
        "about": ("Daily baseload spot prices for Asia-Pacific markets: mean, lowest and highest interval price, and "
                  "the share of intervals below zero, per zone and local delivery day, in each market's own unit. "
                  "Built by scripts/fetch_apac.py."),
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "fetched": fetched,
        "zones": [{"id": z[0], "name": z[1], "short": z[2], "market": z[3], "ccy": z[4], "unit": z[5], "country": z[6]}
                  for z in ZONES],
        "markets": MARKETS,
        "fx_note": "ECB euro reference rates (units of currency per EUR) on publication days; use the latest on or before the day.",
        "fx": dict(sorted(fx.items())),
        "status": status,
        "extra": extra,
        "days": days,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ds, f, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, OUT)


EXTRA_OF = {"NZEM": ["NZ_all"], "NEMS": ["SG_tpc"], "GDPX": ["GD_rt"]}


def merge(path, markets):
    vals, status, extra, fx = load()
    nv, ns, ne, nfx = load(path)
    zones = {z[0] for z in ZONES if z[3] in markets}
    for d, zs in nv.items():
        for z, v in zs.items():
            if z in zones:
                vals.setdefault(d, {})[z] = v
    for d in set(status) | set(ns):
        cur = status.setdefault(d, {})
        for m in markets:
            cur.pop(m, None)
            if m in ns.get(d, {}):
                cur[m] = ns[d][m]
    for d, e in ne.items():
        for m in markets:
            for k in EXTRA_OF.get(m, []):
                if k in e:
                    extra.setdefault(d, {})[k] = e[k]
    for d, r in nfx.items():
        fx.setdefault(d, {}).update(r)
    with open(path, encoding="utf-8") as f:
        new_fetched = json.load(f).get("fetched", {})
    with open(OUT, encoding="utf-8") as f:
        fetched = json.load(f).get("fetched", {})
    fetched.update({m: t for m, t in new_fetched.items() if m in markets})
    save(vals, status, extra, fx, fetched)
    print(f"merged {', '.join(markets)} from {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", help="first day to (re)fetch, YYYY-MM-DD")
    ap.add_argument("--to", dest="end", help="last day, default tomorrow (JEPX publishes it)")
    ap.add_argument("--markets", default="JEPX,NEM,WEM,NZEM,NEMS,IEX,GDPX,KPX,SBMY,WESM")
    ap.add_argument("--merge", help="overlay this file's days for --markets onto the stored file, fetching nothing "
                                    "(the history workflow uses it when the daily run has committed in the meantime)")
    a = ap.parse_args()
    if a.merge:
        merge(a.merge, [m.strip() for m in a.markets.split(",") if m.strip()])
        return
    today = datetime.now(ZoneInfo("Europe/Helsinki")).date()
    end = date.fromisoformat(a.end) if a.end else today + timedelta(days=1)
    vals, status, extra, fx = load()
    fetched = {}
    markets = [m.strip() for m in a.markets.split(",") if m.strip()]
    for m in markets:
        if a.start:
            start = date.fromisoformat(a.start)
        else:   # the daily run: a window that covers revisions and late finals
            start = {"JEPX": today - timedelta(days=10), "NEM": (today.replace(day=1) - timedelta(days=1)).replace(day=1),
                     "WEM": today - timedelta(days=20), "NZEM": today - timedelta(days=12),
                     "NEMS": today - timedelta(days=25), "IEX": today - timedelta(days=12),
                     "GDPX": today - timedelta(days=120), "KPX": today - timedelta(days=10),
                     "SBMY": today - timedelta(days=45), "WESM": today - timedelta(days=35)}[m]   # drafts get confirmed weeks later
        t0 = time.time()
        try:
            res = {"JEPX": fetch_jepx, "NEM": fetch_nem, "WEM": fetch_wem, "NZEM": fetch_nz, "NEMS": fetch_sg, "IEX": fetch_iex, "GDPX": fetch_gd, "KPX": fetch_kr, "SBMY": fetch_my, "WESM": fetch_ph}[m](start, end)
        except Exception as e:  # noqa
            note(f"{m}: FAILED ({type(e).__name__}: {e}); stored days unchanged")
            continue
        got, st_, ex = (res + ({},))[:3]
        for d, zs in got.items():
            vals.setdefault(d, {}).update(zs)
        for d, s in st_.items():
            cur = status.setdefault(d, {})
            for k in [k for k in cur if k == m]:
                del cur[k]
            cur.update(s)
        # days now final: clear the market's flag
        for d in got:
            if d not in st_ or m not in st_.get(d, {}):
                status.get(d, {}).pop(m, None)
        for d, e in ex.items():
            extra.setdefault(d, {}).update(e)
        days = sorted(got)
        note(f"{m}: {len(days)} days ({days[0] if days else '-'} to {days[-1] if days else '-'}) in {time.time() - t0:.0f}s")
        if days:
            fetched[m] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    try:
        since = date.fromisoformat(a.start) - timedelta(days=10) if a.start else today - timedelta(days=45)
        new = fetch_fx(since)
        for d, r in new.items():
            fx.setdefault(d, {}).update(r)
        note(f"ECB: {len(new)} days of rates")
    except Exception as e:  # noqa
        note(f"ECB: FAILED ({type(e).__name__}: {e})")
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f).get("fetched", {})
    old.update(fetched)
    save(vals, status, extra, fx, old)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### Asia-Pacific prices\n\n" + "\n".join(f"- {s}" for s in SUMMARY) + "\n")


if __name__ == "__main__":
    main()

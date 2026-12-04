"""Asian coal and Japan's LNG import price, for the Gas vs coal view of the Asia-Pacific Generation tab.

    python scripts/fetch_newc.py

Sources:
  - ICE Futures Europe, globalCOAL Newcastle Coal Futures (product page 1137; chart data productId 1459, hubId 1296),
    the public data behind ice.com's product page: daily settlement of the next-month contract (M+1), rolling on the
    first business day of each month, as for API2 (scripts/fetch_coal.py). USD/t, 6,000 kcal/kg NAR.
    ICE's chart also lists the month in progress, so last month's M+1 contract can still fill last month.
  - World Bank Commodity Price Data (the Pink Sheet), monthly averages: "Coal, Australian" (USD/t, Newcastle
    6,000 kcal/kg FOB) and "Liquefied natural gas, Japan" (USD/MMBtu, Japan's average LNG import price, mostly
    long-term contracts), from 2015. Published early each month for the month before.

Writes the keys newc and wb in site/data/apac_fuel.json and keeps everything else in the file. A source that
fails keeps its stored values.
"""
import io
import json
import os
import re
import time
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "apac_fuel.json")
ICE = "https://www.ice.com/marketdata/api/productguide/charting"
PRODUCT, HUB = 1459, 1296
PAGE = "https://www.ice.com/products/1137/globalCOAL-Newcastle-Coal-Futures/data"
WB_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WB_FROM = "2015-01"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MAX_MOVE = 0.30
NOTES = []


def note(s):
    print(s, flush=True)
    NOTES.append(s)


def get(url, referer=None):
    last = None
    for i in range(3):
        try:
            h = {"User-Agent": UA, "Accept": "application/json,text/html,*/*"}
            if referer:
                h["Referer"] = referer
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(3 * (i + 1))
    raise last


def first_business_day(y, m):
    d = date(y, m, 1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def m1_window(y, m):
    """The days on which the contract for month (y, m) is M+1: from the first business day of the month before
    up to the day before the first business day of its own month."""
    py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
    return first_business_day(py, pm), first_business_day(y, m) - timedelta(days=1)


def ice(newc):
    today = datetime.now(timezone.utc).date()
    rows = json.loads(get(f"{ICE}/contract-data?productId={PRODUCT}&hubId={HUB}&mode=2", PAGE))
    added = 0
    for c in rows:
        m = re.fullmatch(r"([A-Z][a-z]{2})(\d{2})", c.get("marketStrip") or "")
        if not m or m.group(1) not in MON:
            continue
        y, mo = 2000 + int(m.group(2)), MON.index(m.group(1)) + 1
        a, b = m1_window(y, mo)
        if a > today:
            continue
        b = min(b, today - timedelta(days=1))   # today's bar can still move
        bars = json.loads(get(f"{ICE}/data/historical?marketId={c['marketId']}&historicalSpan=2", PAGE)).get("bars") or []
        for t, v in bars:
            d = datetime.strptime(t, "%a %b %d %H:%M:%S %Y").date()
            if not (a <= d <= b) or not isinstance(v, (int, float)) or v <= 0:
                continue
            k = d.isoformat()
            old = newc.get(k)
            if old and old[1] != c["marketStrip"]:
                continue   # a day already stored from another contract stays
            prev = [newc[x][0] for x in sorted(newc) if x < k][-1:]
            if prev and abs(v / prev[0] - 1) > MAX_MOVE:
                note(f"ICE Newcastle {k}: {v} is over {MAX_MOVE:.0%} from the day before ({prev[0]}), skipped")
                continue
            if old != [v, c["marketStrip"]]:
                added += 1
            newc[k] = [v, c["marketStrip"]]
        time.sleep(1)
    note(f"ICE Newcastle: {added} day(s) added or updated; {len(newc)} stored, last {max(newc) if newc else '-'}")


# ---------------------------------------------------------------- World Bank Pink Sheet (xlsx, read without openpyxl)
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def xlsx_rows(raw, sheet_name):
    z = zipfile.ZipFile(io.BytesIO(raw))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rid = next(s.get(f"{{{NS['r']}}}id") for s in wb.find("m:sheets", NS) if s.get("name") == sheet_name)
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = next(r.get("Target") for r in rels if r.get("Id") == rid)
    path = "xl/" + target.lstrip("/").replace("xl/", "", 1)
    out = []
    for row in ET.fromstring(z.read(path)).find("m:sheetData", NS):
        cells = {}
        for c in row:
            ref = re.match(r"([A-Z]+)", c.get("r")).group(1)
            col = 0
            for ch in ref:
                col = col * 26 + ord(ch) - 64
            v = c.find("m:v", NS)
            if c.get("t") == "s" and v is not None:
                val = shared[int(v.text)]
            elif c.get("t") == "inlineStr":
                val = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
            elif v is not None:
                try:
                    val = float(v.text)
                except ValueError:
                    val = v.text
            else:
                val = None
            cells[col - 1] = val
        out.append([cells.get(i) for i in range(max(cells) + 1)] if cells else [])
    return out


def world_bank(wb):
    page = get(WB_PAGE).decode("utf-8", "replace")
    links = sorted(set(re.findall(r'href="([^"]+CMO-Historical-Data-Monthly\.xlsx)"', page)))
    if not links:
        raise RuntimeError("no CMO-Historical-Data-Monthly.xlsx link on the page")
    rows = xlsx_rows(get(links[0]), "Monthly Prices")
    hi = next(i for i, r in enumerate(rows) if any(isinstance(c, str) and c.startswith("Coal, Australian") for c in r))
    hdr = rows[hi]
    jc = next(j for j, c in enumerate(hdr) if isinstance(c, str) and c.startswith("Coal, Australian"))
    jl = next(j for j, c in enumerate(hdr) if isinstance(c, str) and c.startswith("Liquefied natural gas, Japan"))
    n = 0
    for r in rows[hi + 1:]:
        if not r or not isinstance(r[0], str):
            continue
        m = re.fullmatch(r"(\d{4})M(\d{2})", r[0].strip())
        if not m:
            continue
        k = f"{m.group(1)}-{m.group(2)}"
        if k < WB_FROM:
            continue
        num = lambda x: x if isinstance(x, float) and x > 0 else None   # noqa: E731
        c, lng = num(r[jc] if jc < len(r) else None), num(r[jl] if jl < len(r) else None)
        if c is None and lng is None:
            continue
        if wb.get(k) != [c, lng]:
            n += 1
        wb[k] = [c, lng]
    note(f"World Bank: {n} month(s) added or revised; {len(wb)} stored, last {max(wb) if wb else '-'} ({links[0].rsplit('/', 1)[-1]})")


def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            ds = json.load(f)
    except FileNotFoundError:
        ds = {}
    newc = dict(ds.get("newc", {}).get("days", {}))
    wb = dict(ds.get("wb", {}).get("months", {}))
    try:
        ice(newc)
    except Exception as e:  # noqa
        note(f"ICE Newcastle failed: {type(e).__name__}: {e}")
    try:
        world_bank(wb)
    except Exception as e:  # noqa
        note(f"World Bank failed: {type(e).__name__}: {e}")
    ds["newc"] = {"name": "Newcastle coal, next month", "unit": "USD/t", "mwh_per_t": 6.978,
                  "source": "ICE Futures Europe, globalCOAL Newcastle Coal Futures: daily settlement of the next-month contract, "
                            "rolling on the first business day of each month",
                  "url": "https://www.ice.com/products/1137/globalCOAL-Newcastle-Coal-Futures/data", "days": dict(sorted(newc.items()))}
    ds["wb"] = {"name": "World Bank monthly prices", "fields": ["coal_au_usd_t", "lng_japan_usd_mmbtu"],
                "source": "World Bank Commodity Price Data (the Pink Sheet), monthly averages: Coal, Australian (Newcastle 6,000 kcal/kg FOB) "
                          "and Liquefied natural gas, Japan (Japan's average LNG import price)",
                "url": WB_PAGE, "months": dict(sorted(wb.items()))}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(ds, f, separators=(",", ":"))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### Newcastle coal and World Bank prices\n\n" + "\n".join(f"- {n}" for n in NOTES) + "\n")


if __name__ == "__main__":
    main()

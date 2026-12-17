"""LNG imports of Japan, South Korea and China, by month, and Japan's power companies' weekly LNG stocks:
site/data/apac_lng.json, for the Fuel & CO2 tab of the Asia-Pacific Market data.

Sources (all official, free, no key):
  - JP: Ministry of Finance, Trade Statistics of Japan, the monthly release PDF (customs.go.jp/toukei/shinbun/
    trade-st_e/YYYY/YYYYMM{4,5,6,7}e.pdf: 4 and 5 provisional, 6 detailed, 7 confirmed, about a year later): the first LNG line of the imports table,
    thousand tonnes and million yen.
  - KR: Korea Customs Service, trade statistics (tradedata.go.kr, 수출입 실적 품목별), HS 271111 natural gas,
    liquefied, monthly imports in tonnes and thousand US dollars (the query the site's own page sends).
  - CN: LNG: the JODI Gas World Database (jodidata.org, IMPLNG in thousand tonnes; China's own figures come from
    customs, reported to JODI; JODI marks them as not assessed). About three months later than customs.
    Total gas imports (pipeline and LNG): General Administration of Customs, English site, table (6) China's Major
    Imports by Quantity and Value, the line "Natural gases" (10,000 tonnes), month column; and for history the NBS
    English "Energy Production in <month>" releases, which quote the month's natural gas imports; customs wins where
    both exist (it is read after). Shown for the months JODI hasn't reached.
  - JP stocks: METI (Agency for Natural Resources and Energy), 発電用LNGの在庫状況 (weekly, the large power
    companies' end-of-week LNG stocks, 10,000 tonnes); the PDF shows the last few months, so the series builds up.

Storage: {"months": {"JP": {YYYY-MM: [kt, value, status]}, "KR": {...: [kt, kUSD]}, "CN": {...: [kt]},
"CN_gas": {...: [kt]}}, "stocks": {YYYY-MM-DD: kt}, "meta": {...}}. Japan's value is million yen, Korea's
thousand US dollars.

    python scripts/fetch_lng_imports.py            # recent months (and any history still missing)
    python scripts/fetch_lng_imports.py --full     # everything again
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "apac_lng.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
FIRST = "2016-01"
META = {
    "JP": {"name": "Japan", "source": "Ministry of Finance, Trade Statistics of Japan (monthly release)",
           "url": "https://www.customs.go.jp/toukei/shinbun/happyou_e.htm", "unit": "thousand tonnes; value in million yen"},
    "KR": {"name": "South Korea", "source": "Korea Customs Service, trade statistics (HS 271111, natural gas, liquefied)",
           "url": "https://tradedata.go.kr/cts/index.do", "unit": "thousand tonnes; value in thousand US dollars"},
    "CN": {"name": "China", "source": "JODI Gas World Database (China's customs figures)",
           "url": "https://www.jodidata.org/gas/database/data-downloads.aspx", "unit": "thousand tonnes"},
    "CN_gas": {"name": "China, all gas imports", "source": "General Administration of Customs, table (6) China's Major Imports by Quantity and Value, natural gases",
               "url": "http://english.customs.gov.cn/statics/report/monthly.html", "unit": "thousand tonnes (pipeline and LNG)"},
    "stocks": {"name": "Japan, power companies' LNG stocks", "source": "METI, Agency for Natural Resources and Energy: 発電用LNGの在庫状況 (weekly)",
               "url": "https://www.enecho.meti.go.jp/category/electricity_and_gas/electricity_measures/pdf/denryoku_LNG_stock.pdf",
               "unit": "thousand tonnes, end of week"},
}


def note(*a):
    print(*a, flush=True)


def get(url, data=None, ref=None, headers=None, timeout=90, tries=3):
    h = {"User-Agent": UA, "Referer": ref or url}
    h.update(headers or {})
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410) or i == tries - 1:
                raise
        except Exception:  # noqa
            if i == tries - 1:
                raise
        time.sleep(3 * (i + 1))


def pdf_text(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b)
        f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, timeout=120).stdout


def num(s):
    s = s.replace(",", "").replace("‑", "-").replace("−", "-").strip()
    return float(s)


def ym(y, m):
    return f"{y:04d}-{m:02d}"


def months(a, b):
    y, m = int(a[:4]), int(a[5:7])
    while ym(y, m) <= b:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def last_month():
    t = date.today()
    return ym(t.year - (t.month == 1), 12 if t.month == 1 else t.month - 1)


# ---------------------------------------------------------------- Japan, Ministry of Finance
def jp_month(y, m):
    """(thousand tonnes, million yen, 'detailed'|'provisional') from the monthly release, or None."""
    # 7: confirmed (released about a year later), 6: detailed, 5 and 4: provisional
    for kind, status in (("7", "confirmed"), ("6", "detailed"), ("5", "provisional"), ("4", "provisional")):
        u = f"https://www.customs.go.jp/toukei/shinbun/trade-st_e/{y}/{y}{m:02d}{kind}e.pdf"
        try:
            t = pdf_text(get(u, ref="https://www.customs.go.jp/toukei/shinbun/happyou_e.htm", tries=2))
        except Exception:  # noqa
            continue
        # Japan exports next to no LNG, so the first LNG line is the imports total (the lines after it: by area)
        for l in t.splitlines():
            mm = re.match(r"\s*LNG\s+TMT\s+([\d,]+)\s+(\S+)\s+([\d,]+)", l)
            if mm:
                return num(mm.group(1)), num(mm.group(3)), status
    return None


def fetch_jp(have, full):
    out, todo = {}, []
    lm = last_month()
    for y, m in months(FIRST, lm):
        k = ym(y, m)
        cur = have.get(k)
        # read again: missing months, provisional ones, and the last three months
        if full or not cur or (len(cur) > 2 and cur[2] != "confirmed" and k >= shift(lm, -15)) or k >= shift(lm, -2):
            todo.append((y, m))
    for y, m in todo:
        r = jp_month(y, m)
        if r:
            out[ym(y, m)] = [r[0], r[1], r[2]]
        time.sleep(0.3)
    note(f"JP: {len(out)} of {len(todo)} months read")
    return out


def shift(k, n):
    y, m = int(k[:4]), int(k[5:7]) + n
    while m < 1:
        y, m = y - 1, m + 12
    while m > 12:
        y, m = y + 1, m - 12
    return ym(y, m)


# ---------------------------------------------------------------- South Korea, Korea Customs Service
def fetch_kr(have, full):
    out = {}
    lm = last_month()
    start = FIRST if full or not have else shift(max(have), -3)
    for y in range(int(start[:4]), int(lm[:4]) + 1):
        q = {"tradeKind": "ETS_MNK_1020000A", "priodKind": "MON", "priodFr": f"{y}01", "priodTo": f"{y}12", "statsBase": "acptDd",
             "ttwgTpcd": "1000", "showPagingLine": "100", "sortColumn": "", "sortOrder": "", "hsSgnGrpCol": "HS6_SGN",
             "hsSgnWhrCol": "HS6_SGN", "hsSgn": "271111"}
        b = get("https://tradedata.go.kr/cts/hmpg/retrieveTrade.do", data=urllib.parse.urlencode(q).encode(), ref="https://tradedata.go.kr/cts/index.do",
                headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest"})
        j = json.loads(b.decode("utf-8"))
        for o in j.get("items") or []:
            mm = re.match(r"(\d{4})\.(\d{2})$", str(o.get("priodTitle", "")).strip())
            if mm and str(o.get("hsSgn", "")).strip() == "271111":
                t = num(str(o.get("impTtwg") or "0"))   # tonnes
                out[f"{mm.group(1)}-{mm.group(2)}"] = [round(t / 1000, 1), num(str(o.get("impUsdAmt") or "0"))]
        time.sleep(0.5)
    note(f"KR: {len(out)} months ({min(out) if out else '-'} to {max(out) if out else '-'})")
    return out


# ---------------------------------------------------------------- China
def fetch_cn_jodi():
    b = get("https://www.jodidata.org/jodi-publisher/gas/31/GAS_world_NewFormat.zip", ref="https://www.jodidata.org/gas/database/data-downloads.aspx")
    z = zipfile.ZipFile(io.BytesIO(b))
    lines = z.read(z.infolist()[0].filename).decode("utf-8", "replace").splitlines()
    head = lines[0].split(",")
    ix = {h: i for i, h in enumerate(head)}
    out = {}
    for l in lines[1:]:
        r = l.split(",")
        if len(r) < len(head) or r[ix["REF_AREA"]] != "CN" or r[ix["FLOW_BREAKDOWN"]] != "IMPLNG" or r[ix["UNIT_MEASURE"]] not in ("KTONS", "KT"):
            continue
        k, v = r[ix["TIME_PERIOD"]], r[ix["OBS_VALUE"]]
        try:
            if k >= FIRST and v not in ("", "-", "x"):
                out[k] = [float(v)]
        except ValueError:
            pass
    note(f"CN (JODI): {len(out)} months ({min(out) if out else '-'} to {max(out) if out else '-'})")
    return out


MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def fetch_cn_customs():
    """Natural gases (pipeline and LNG), from table (6) of each month the English site lists."""
    base = "http://english.customs.gov.cn"
    out = {}
    seen = set()
    for page in (base + "/Statistics/Statistics?ColumnId=1", base + "/Statistics/Statistics?ColumnId=1&page=2", base + "/statics/report/preliminary.html"):
        try:
            h = get(page, ref=base + "/").decode("utf-8", "replace")
        except Exception as e:  # noqa
            note(f"CN customs list {page}: {type(e).__name__}")
            continue
        for a, n in re.findall(r'href="([^"]+)"[^>]*>([^<]{4,160})<', h):
            n = re.sub(r"\s+", " ", n).replace("&#39;", "'")
            mm = re.search(r"Major Imports by Quantity and Value,\s*([A-Za-z]{3})[a-z]*\.?\s*(\d{4})\s*\(in CNY\)", n)
            if not mm:
                continue
            k = ym(int(mm.group(2)), MON[mm.group(1).lower()])
            if k in seen:
                continue
            seen.add(k)
            try:
                t = get(a if a.startswith("http") else base + a, ref=base + "/").decode("utf-8", "replace")
            except Exception as e:  # noqa
                note(f"CN customs {k}: {type(e).__name__}")
                continue
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
                cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).replace("&nbsp;", " ").strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
                if cells and cells[0].lower().startswith("natural gas"):
                    try:
                        out[k] = [round(num(cells[2]) * 10, 1)]   # 10,000 tonnes -> thousand tonnes
                    except (ValueError, IndexError):
                        pass
                    break
            time.sleep(0.5)
    note(f"CN (customs, all gas): {sorted(out.items())}")
    return out


def fetch_cn_nbs(first=FIRST):
    """Natural gas imports (pipeline and LNG), monthly, from NBS's English "Energy Production in <month>" releases:
    the sentence on gas imports in the month's paragraph (before "From January to ...")."""
    sys.path.insert(0, HERE)
    lst = "https://www.stats.gov.cn/english/PressRelease/"
    out, seen = {}, set()
    for i in range(0, 150):
        u = lst + ("index.html" if i == 0 else f"index_{i}.html")
        try:
            t = get(u, ref=lst, timeout=60, tries=3).decode("utf-8", "replace")
        except Exception as e:  # noqa
            note(f"CN NBS list {i}: {type(e).__name__}")
            break
        found = re.findall(r'href="([^"]+)"[^>]*>([^<]*Energy Production[^<]*)<', t)
        if found:
            note(f"CN NBS list {i}: {[n for _, n in found]}")
        for h, title in found:
            mm = re.search(r"in\s+([A-Za-z]+)\s+(\d{4})", title)
            if not mm or mm.group(1)[:3].lower() not in MON:
                continue
            k = ym(int(mm.group(2)), MON[mm.group(1)[:3].lower()])
            if k in seen or k < first:
                continue
            seen.add(k)
            try:
                body = get(h if h.startswith("http") else lst + h.lstrip("./"), ref=lst, timeout=60, tries=3).decode("utf-8", "replace")
            except Exception:  # noqa
                continue
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body.replace("&nbsp;", " ")))
            # the month's sentence comes first, the January-to-date one after it
            g = re.search(r"(?:import[^.]{0,60}?natural gas|natural gas import)[^.]{0,80}?(\d+(?:\.\d+)?)\s*(million|10,000|thousand)\s*(?:tons|tonnes)", x, re.I)
            if g:
                v = float(g.group(1)) * {"million": 1000, "10,000": 10, "thousand": 1}[g.group(2).lower()]
                if v < 25000:   # a month, not January to date
                    out[k] = [round(v, 1)]
            else:
                j = x.lower().find("of natural gas")
                j = x.lower().find("import", x.lower().find("production of natural gas"))
                note(f"CN NBS {k}: no import sentence; {x[max(0, j - 80):j + 220] if j >= 0 else x[:200]}")
            time.sleep(0.4)
        dates = re.findall(r'href="\./(20\d{2})(\d{2})/t', t)
        if dates and max(f"{a}-{b}" for a, b in dates) < first:   # the whole page is older (a page can carry an older link)
            break
        time.sleep(0.6)
    note(f"CN (NBS, all gas): {len(out)} months ({min(out) if out else '-'} to {max(out) if out else '-'})")
    return out


# ---------------------------------------------------------------- Japan, METI weekly stocks
def fetch_stocks():
    t = pdf_text(get(META["stocks"]["url"], ref="https://www.enecho.meti.go.jp/"))
    t = re.sub(r"[ \u3000]+", " ", t)
    era = re.search(r"令和\s*(\d+)\s*年\s*(\d+)\s*月\s*(\d+)\s*日", t)
    if not era:
        note("stocks: no date on the page")
        return {}
    pub = date(2018 + int(era.group(1)), int(era.group(2)), int(era.group(3)))
    out = {}
    for m, d, v in re.findall(r"(\d{1,2})\s*/\s*(\d{1,2})\s*時点\s*(\d{2,4})\b", t):
        m, d = int(m), int(d)
        y = pub.year - (1 if m > pub.month + 1 else 0)
        try:
            k = date(y, m, d)
        except ValueError:
            continue
        if k <= pub:
            out[k.isoformat()] = int(v) * 10   # 10,000 tonnes -> thousand tonnes
    note(f"stocks: {len(out)} weeks to {max(out) if out else '-'} (page of {pub})")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    try:
        with open(a.out, encoding="utf-8") as f:
            ds = json.load(f)
    except Exception:  # noqa
        ds = {}
    ds.setdefault("months", {})
    ds.setdefault("stocks", {})
    for k, fn in (("JP", lambda: fetch_jp(ds["months"].get("JP", {}), a.full)), ("KR", lambda: fetch_kr(ds["months"].get("KR", {}), a.full)),
                  ("CN", fetch_cn_jodi), ("CN_gas", lambda: fetch_cn_nbs(shift(last_month(), -15 if a.full or not ds["months"].get("CN_gas") else -3))),
                  ("CN_gas", fetch_cn_customs)):
        try:
            got = fn()
            ds["months"].setdefault(k, {}).update(got)
        except Exception as e:  # noqa
            note(f"{k} failed: {type(e).__name__}: {str(e)[:200]}")
    try:
        ds["stocks"].update(fetch_stocks())
    except Exception as e:  # noqa
        note(f"stocks failed: {type(e).__name__}: {str(e)[:200]}")
    for k in ds["months"]:
        ds["months"][k] = dict(sorted(ds["months"][k].items()))
    ds["stocks"] = dict(sorted(ds["stocks"].items()))
    ds["meta"] = META
    ds["about"] = "LNG imports by month (thousand tonnes) and Japan's power companies' weekly LNG stocks. Built by scripts/fetch_lng_imports.py."
    ds["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(ds, f, ensure_ascii=False, separators=(",", ":"))
    for k, v in ds["months"].items():
        if v:
            ks = sorted(v)
            note(f"{k}: {len(ks)} months, {ks[0]} to {ks[-1]}; last {ks[-1]} {v[ks[-1]]}")


if __name__ == "__main__":
    sys.exit(main())

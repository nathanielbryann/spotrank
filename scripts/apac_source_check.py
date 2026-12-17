"""One-off diagnostic for the Asia-Pacific Spot Price Daily: can a GitHub runner reach each source,
and what do the files look like? Changes nothing on the site; writes diagnostics/apac/.

    python scripts/apac_source_check.py
"""
import gzip
import html
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "diagnostics", "apac")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
JAR = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(JAR))
REPORT = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    REPORT.append(s)


def get(url, data=None, headers=None, timeout=60):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en,ja;q=0.8", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=h)
    t = time.time()
    with OPENER.open(req, timeout=timeout) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return r.status, dict(r.headers), body, time.time() - t


def save(name, body):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(body)


def section(title):
    log("")
    log("## " + title)


def attempt(label, fn):
    try:
        fn()
    except Exception as e:  # noqa
        log(f"- {label}: FAILED {type(e).__name__}: {str(e)[:300]}")
        if isinstance(e, urllib.error.HTTPError):
            try:
                body = e.read()[:600]
                log("  body: " + body.decode("utf-8", "replace").replace("\n", " ")[:600])
            except Exception:
                pass


def links(body, pat):
    txt = body.decode("utf-8", "replace")
    found = set(re.findall(r'(?:href|src|action|data-[a-z-]+)=["\']([^"\']+)["\']', txt))
    return sorted(x for x in found if re.search(pat, x, re.I))


def head_text(body, n=6, enc="utf-8"):
    lines = body.decode(enc, "replace").splitlines()
    return lines[:n]


# ---------------------------------------------------------------- Japan (JEPX)
def jepx():
    section("Japan: JEPX day-ahead (spot) prices")
    page = "https://www.jepx.jp/electricpower/market-data/spot/"

    def p():
        st, hd, body, dt = get(page)
        log(f"- spot page {page}: HTTP {st}, {len(body)} bytes, {dt:.1f}s")
        save("jepx_spot_page.html", body)
        js = links(body, r"\.js|download|csv|php")
        log("  scripts/links: " + ", ".join(js[:40]))
        for src in js:
            if src.endswith(".js") and "jquery" not in src.lower():
                u = urllib.parse.urljoin(page, src)
                try:
                    _, _, jb, _ = get(u, headers={"Referer": page})
                    t = jb.decode("utf-8", "replace")
                    hits = sorted(set(re.findall(r"[\"']([^\"']*(?:download|csv|\.php)[^\"']*)[\"']", t, re.I)))
                    if hits:
                        log(f"  {src}: " + " | ".join(hits[:20]))
                        save("jepx_" + os.path.basename(src.split("?")[0]), jb)
                except Exception as e:
                    log(f"  {src}: {e}")
    attempt("JEPX page", p)

    fy = date.today().year if date.today().month >= 4 else date.today().year - 1
    fname = f"spot_summary_{fy}.csv"
    tries = [
        ("POST /_download.php", "https://www.jepx.jp/_download.php", {"dir": "spot_summary", "file": fname}),
        ("GET /js/csv_read.php", f"https://www.jepx.jp/js/csv_read.php?dir=spot_summary&file={fname}", None),
        ("GET /market/excel", f"https://www.jepx.jp/market/excel/spot_{fy}.csv", None),
    ]
    for label, url, data in tries:
        def t(label=label, url=url, data=data):
            st, hd, body, dt = get(url, data=data, headers={"Referer": page, "Origin": "https://www.jepx.jp"})
            ctype = hd.get("Content-Type", "")
            log(f"- {label}: HTTP {st}, {ctype}, {len(body)} bytes, {dt:.1f}s")
            for enc in ("shift_jis", "cp932", "utf-8"):
                try:
                    lines = body.decode(enc).splitlines()
                    break
                except Exception:
                    lines = None
            if lines and len(body) > 1000:
                log(f"  decoded as {enc}; first lines:")
                for ln in lines[:3]:
                    log("    " + ln[:400])
                log("  last line: " + lines[-1][:400])
                save(f"jepx_{fname}", body)
            else:
                log("  body: " + body[:300].decode("utf-8", "replace"))
        attempt(label, t)


# ---------------------------------------------------------------- Australia (AEMO NEM)
def nem():
    section("Australia: AEMO NEM regional prices")
    ym = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y%m")
    cur = date.today().strftime("%Y%m")
    for y in (ym, cur):
        url = f"https://aemo.com.au/aemo/data/nem/priceanddemand/PRICE_AND_DEMAND_{y}_NSW1.csv"

        def a(url=url):
            st, hd, body, dt = get(url)
            lines = head_text(body, 4)
            log(f"- aggregated CSV {url.rsplit('/', 1)[1]}: HTTP {st}, {len(body)} bytes, {dt:.1f}s")
            for ln in lines:
                log("    " + ln)
            log("    last: " + body.decode("utf-8", "replace").strip().splitlines()[-1])
        attempt("aggregated CSV", a)

    def pp():
        base = "https://nemweb.com.au/Reports/Current/Public_Prices/"
        st, hd, body, dt = get(base)
        files = re.findall(r'href="([^"]+\.zip)"', body.decode("utf-8", "replace"), re.I)
        log(f"- NEMweb Public_Prices listing: HTTP {st}, {len(files)} zip files; last 3: {files[-3:]}")
        if files:
            u = urllib.parse.urljoin(base, files[-1])
            _, _, zb, dt = get(u)
            z = zipfile.ZipFile(io.BytesIO(zb))
            n = z.namelist()[0]
            rows = z.read(n).decode("utf-8", "replace").splitlines()
            tables = sorted(set(",".join(r.split(",")[1:3]) for r in rows if r.startswith("I,")))
            log(f"  {n}: {len(zb)} bytes, {len(rows)} rows, tables: {tables}")
    attempt("NEMweb Public_Prices", pp)

    def arch():
        base = "https://nemweb.com.au/Reports/Archive/Public_Prices/"
        st, hd, body, dt = get(base)
        files = re.findall(r'href="([^"]+\.zip)"', body.decode("utf-8", "replace"), re.I)
        log(f"- NEMweb Public_Prices archive: HTTP {st}, {len(files)} files; first/last: {files[:2]} {files[-2:]}")
    attempt("NEMweb archive", arch)


# ---------------------------------------------------------------- Western Australia (WEM)
def wem():
    section("Western Australia: AEMO WEM")
    base = "https://data.wa.aemo.com.au/public/public-data/datafiles/"

    def a():
        st, hd, body, dt = get(base)
        dirs = re.findall(r'href="([^"]+/)"', body.decode("utf-8", "replace"))
        dirs = [d.rstrip("/").rsplit("/", 1)[-1] for d in dirs]
        log(f"- datafiles listing: HTTP {st}, {len(dirs)} folders")
        log("  " + ", ".join(dirs))
        for d in dirs:
            if re.search(r"price|trading", d, re.I):
                u = urllib.parse.urljoin(base, d + "/")
                try:
                    _, _, b2, _ = get(u)
                    t2 = b2.decode("utf-8", "replace")
                    items = re.findall(r'href="([^"]+)"', t2)
                    items = [i.rsplit("/", 1)[-1] or i for i in items if not i.endswith("datafiles/")]
                    log(f"  {d}/: {len(items)} entries; last 4: {items[-4:]}")
                except Exception as e:
                    log(f"  {d}/: {e}")
    attempt("WEM datafiles", a)

    def rtp():
        cands = [base + "reference-trading-price/", "https://data.wa.aemo.com.au/public/market-data/wemde/referenceTradingPrice/"]
        for u in cands:
            try:
                st, hd, body, dt = get(u)
                t = body.decode("utf-8", "replace")
                items = re.findall(r'href="([^"]+)"', t)
                log(f"- {u}: HTTP {st}, {len(items)} links; last 5: {items[-5:]}")
                # one file, if any
                files = [i for i in items if re.search(r"\.(csv|json|zip)$", i, re.I)]
                if not files:
                    subs = [i for i in items if i.endswith("/") and len(i) > len(urllib.parse.urlparse(u).path)]
                    if subs:
                        u2 = urllib.parse.urljoin(u, subs[-1])
                        _, _, b2, _ = get(u2)
                        files = [urllib.parse.urljoin(u2, i) for i in re.findall(r'href="([^"]+)"', b2.decode("utf-8", "replace"))
                                 if re.search(r"\.(csv|json|zip)$", i, re.I)]
                        log(f"  {subs[-1]}: last files {files[-3:]}")
                if files:
                    fu = urllib.parse.urljoin(u, files[-1])
                    _, _, fb, _ = get(fu)
                    if fu.endswith(".zip"):
                        z = zipfile.ZipFile(io.BytesIO(fb)); fb = z.read(z.namelist()[0])
                    log(f"  sample {fu.rsplit('/', 1)[-1]} ({len(fb)} bytes): " + fb[:700].decode("utf-8", "replace").replace("\n", " | "))
            except Exception as e:
                log(f"- {u}: {type(e).__name__} {e}")
    attempt("WEM RTP", rtp)


# ---------------------------------------------------------------- New Zealand (EA / EMI)
def nz():
    section("New Zealand: Electricity Authority final/interim energy prices")
    blob = "https://emidatasets.blob.core.windows.net/publicdata"
    prefix = "Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/"

    def lst():
        names, marker = [], ""
        for _ in range(20):
            u = f"{blob}?restype=container&comp=list&prefix={urllib.parse.quote(prefix)}&maxresults=5000" + (f"&marker={marker}" if marker else "")
            st, hd, body, dt = get(u)
            t = body.decode("utf-8", "replace")
            names += re.findall(r"<Name>([^<]+)</Name>", t)
            m = re.search(r"<NextMarker>([^<]*)</NextMarker>", t)
            marker = m.group(1) if m else ""
            if not marker:
                break
        log(f"- blob listing: {len(names)} files")
        log("  first: " + ", ".join(names[:3]))
        log("  last: " + ", ".join(names[-6:]))
        bym = [n for n in names if "/ByMonth/" in n]
        log(f"  ByMonth: {len(bym)} files, first {bym[:1]}, last {bym[-2:]}")
        daily = [n for n in names if re.search(r"/\d{8}_FinalEnergyPrices(_I)?\.csv$", n)]
        log(f"  daily files: {len(daily)}, earliest {daily[:1]}")
        if daily:
            st, hd, body, dt = get(f"{blob}/{urllib.parse.quote(daily[-1])}")
            lines = body.decode("utf-8", "replace").splitlines()
            log(f"  {daily[-1].rsplit('/', 1)[-1]}: {len(body)} bytes, {len(lines)} lines, {dt:.1f}s")
            for ln in lines[:3]:
                log("    " + ln)
            nodes = sorted(set(l.split(",")[2] for l in lines[1:] if l.count(",") >= 3))
            log(f"  {len(nodes)} nodes; OTA2201 in: {'OTA2201' in nodes}, BEN2201 in: {'BEN2201' in nodes}, HAY2201 in: {'HAY2201' in nodes}")
    attempt("EMI blob", lst)

    def site():
        u = "https://www.ea.govt.nz/data-and-insights/datasets/wholesale/dispatch-and-pricing/final-energy-prices/"
        st, hd, body, dt = get(u)
        log(f"- EA Data & insights page: HTTP {st}, {len(body)} bytes; csv links: {links(body, r'csv|blob')[:6]}")
    attempt("EA hub", site)


# ---------------------------------------------------------------- Singapore (EMC)
def sg():
    section("Singapore: EMC USEP")
    pages = ["https://www.emcsg.com/marketdata/priceinformation", "https://www.nems.emcsg.com/nems-prices",
             "https://www.emcsg.com/marketdata/priceinformation?force_isolation=true"]
    for u in pages:
        def a(u=u):
            st, hd, body, dt = get(u)
            log(f"- {u}: HTTP {st}, {len(body)} bytes, {dt:.1f}s, final URL cookies {len(JAR)}")
            save("emc_" + re.sub(r"[^a-z0-9]+", "_", u.split("//", 1)[1].lower())[:60] + ".html", body)
            log("  download/csv/api links: " + " | ".join(links(body, r"download|csv|api|export|price")[:40]))
            t = body.decode("utf-8", "replace")
            forms = re.findall(r"<form[^>]*>", t, re.I)
            log("  forms: " + " | ".join(forms[:6]))
            js = links(body, r"\.js")
            log("  scripts: " + ", ".join(js[:25]))
            m = re.findall(r"USEP[^<]{0,80}", t)
            log("  USEP mentions: " + " || ".join(m[:5]))
        attempt(u, a)


# ---------------------------------------------------------------- ECB
def ecb():
    section("ECB euro reference rates")

    def a():
        u = ("https://data-api.ecb.europa.eu/service/data/EXR/D.JPY+SGD+AUD+NZD+INR.EUR.SP00.A"
             f"?startPeriod={(date.today() - timedelta(days=7)).isoformat()}&format=csvdata")
        st, hd, body, dt = get(u)
        lines = body.decode("utf-8").splitlines()
        hdr = lines[0].split(",")
        i, j, k = hdr.index("CURRENCY"), hdr.index("TIME_PERIOD"), hdr.index("OBS_VALUE")
        log(f"- HTTP {st}, {len(lines) - 1} rows")
        for ln in lines[1:]:
            c = ln.split(",")
            log(f"    {c[i]} {c[j]} {c[k]}")
    attempt("ECB", a)


def sg2():
    section("Singapore round 2: EMC scripts and downloads")
    base = "https://www.nems.emcsg.com"
    page = base + "/nems-prices"
    try:
        get(page)
    except Exception as e:
        log(f"- page: {e}")
    for js in ("chartsPricing.js", "chartMaster.js", "marketDataValidation.js", "chartsHome.js", "scripts.min.js"):
        u = f"{base}/Themes/Project/EMC/js/{js}?rel=109"
        try:
            _, _, jb, _ = get(u, headers={"Referer": page})
            t = jb.decode("utf-8", "replace")
            save("emc_" + js, jb)
            eps = sorted(set(re.findall(r"[\"'](/api/[^\"']+|https?://[^\"']*api[^\"']*)[\"']", t)))
            log(f"- {js}: {len(jb)} bytes; endpoints: {eps[:30]}")
        except Exception as e:
            log(f"- {js}: {e}")
    y = (date.today() - timedelta(days=1)).isoformat()
    old = (date.today() - timedelta(days=12)).isoformat()
    for label, params in [("final USEP, 12 days ago", {"value": "1", "fromDate": old, "toDate": old, "tpcValue": "1"}),
                          ("final USEP, yesterday", {"value": "1", "fromDate": y, "toDate": y, "tpcValue": "1"}),
                          ("WEP, 12 days ago", {"value": "5", "fromDate": old, "toDate": old, "tpcValue": "1"}),
                          ("TPC, 12 days ago", {"value": "25", "fromDate": old, "toDate": old, "tpcValue": "1"}),
                          ("tab realtime blank", {"value": "", "fromDate": y, "toDate": y, "tpcValue": "1"}),
                          ("tab realtime RT", {"value": "RT", "fromDate": y, "toDate": y, "tpcValue": "1"})]:
        def a(label=label, params=params):
            u = base + "/api/sitecore/DataSync/DataDownload?" + urllib.parse.urlencode(params)
            st, hd, body, dt = get(u, headers={"Referer": page})
            log(f"- {label}: HTTP {st}, {hd.get('Content-Type')}, {hd.get('Content-Disposition')}, {len(body)} bytes")
            for ln in body.decode("utf-8", "replace").splitlines()[:5]:
                log("    " + ln[:300])
        attempt(label, a)


def wem2():
    section("Western Australia round 2")
    base = "https://data.wa.aemo.com.au/public/public-data/datafiles/"
    try:
        st, hd, body, dt = get(base)
        t = body.decode("utf-8", "replace")
        dirs = [d.rstrip("/").rsplit("/", 1)[-1] for d in re.findall(r'href="([^"]+/)"', t, re.I)]
        log(f"- datafiles: {len(dirs)} folders: " + ", ".join(dirs))
        for d in dirs:
            if re.search(r"price|trading|clearing", d, re.I):
                u = urllib.parse.urljoin(base, d + "/")
                _, _, b2, _ = get(u)
                items = re.findall(r'href="([^"]+)"', b2.decode("utf-8", "replace"), re.I)
                items = [i.rstrip("/").rsplit("/", 1)[-1] for i in items][1:]
                log(f"  {d}/: {len(items)} entries; first 2 {items[:2]}; last 4: {items[-4:]}")
                files = [i for i in items if re.search(r"\.(csv|json|zip)$", i, re.I)]
                if files:
                    _, _, fb, _ = get(urllib.parse.urljoin(u, files[-1]))
                    if files[-1].lower().endswith(".zip"):
                        z = zipfile.ZipFile(io.BytesIO(fb)); fb = z.read(z.namelist()[0])
                    log(f"    sample {files[-1]} ({len(fb)} bytes): " + fb[:600].decode("utf-8", "replace").replace("\n", " | "))
    except Exception as e:
        log(f"- {type(e).__name__} {e}")


def sg3():
    section("Singapore round 3: provisional (real-time) USEP for recent days")
    base = "https://www.nems.emcsg.com"
    page = base + "/nems-prices"
    get(page)
    today = date.today().isoformat()
    y = (date.today() - timedelta(days=1)).isoformat()
    for label, path, params in [
        ("TableChart 7-day period-based (14)", "/api/DataSync/TableChart", {"value": "14", "fromDate": today, "toDate": today, "tpcValue": "1"}),
        ("TableChart 7-day period-based (14), runDate=yesterday", "/api/DataSync/TableChart", {"value": "14", "fromDate": y, "toDate": y, "tpcValue": "1"}),
        ("TableChart 7-day daily avg (17)", "/api/DataSync/TableChart", {"value": "17", "fromDate": today, "toDate": today, "tpcValue": "1"}),
        ("Download 7-day period-based (14)", "/api/sitecore/DataSync/DataDownload", {"value": "14", "fromDate": today, "toDate": today, "tpcValue": "1"}),
        ("Download real-time (10)", "/api/sitecore/DataSync/DataDownload", {"value": "10", "fromDate": today, "toDate": today, "tpcValue": "1"}),
        ("Download 72-period (12)", "/api/sitecore/DataSync/DataDownload", {"value": "12", "fromDate": today, "toDate": today, "tpcValue": "1"}),
        ("Final USEP 7 business days ago", "/api/sitecore/DataSync/DataDownload", {"value": "1", "fromDate": (date.today() - timedelta(days=9)).isoformat(), "toDate": (date.today() - timedelta(days=7)).isoformat(), "tpcValue": "1"}),
        ("Final USEP, 40-day range", "/api/sitecore/DataSync/DataDownload", {"value": "1", "fromDate": "2026-09-01", "toDate": "2026-10-10", "tpcValue": "1"}),
        ("Final USEP, 2024-01-01..01-31", "/api/sitecore/DataSync/DataDownload", {"value": "1", "fromDate": "2024-01-01", "toDate": "2024-01-31", "tpcValue": "1"}),
        ("Final USEP, year 2025", "/api/sitecore/DataSync/DataDownload", {"value": "1", "year": "2025", "tpcValue": "1"}),
    ]:
        def a(label=label, path=path, params=params):
            u = base + path + "?" + urllib.parse.urlencode(params)
            st, hd, body, dt = get(u, headers={"Referer": page, "X-Requested-With": "XMLHttpRequest"})
            t = body.decode("utf-8", "replace")
            lines = t.splitlines()
            log(f"- {label}: HTTP {st}, {hd.get('Content-Type')}, {len(body)} bytes, {len(lines)} lines")
            if t.lstrip().startswith("{"):
                log("    " + t[:1500])
            else:
                for ln in lines[:3] + (["..."] + lines[-3:] if len(lines) > 6 else []):
                    log("    " + ln[:300])
        attempt(label, a)


# ---------------------------------------------------------------- round 4: generation and JKM
def jkm():
    section("JKM: ICE JKM LNG (Platts) Future, product 6753280")
    from playwright.sync_api import sync_playwright
    caps = []
    page = "https://www.ice.com/products/6753280/JKM-LNG-PLATTS-Future/data"
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        pg.on("response", lambda r: caps.append((r.url, r.status)) if ("/api/" in r.url or r.request.resource_type in ("xhr", "fetch")) else None)
        try:
            resp = pg.goto(page, wait_until="networkidle", timeout=90000)
            log(f"- page: HTTP {resp.status if resp else '?'}")
        except Exception as e:  # noqa
            log(f"- page failed: {e}")
        pg.wait_for_timeout(6000)
        b.close()
    cd = [u for u, s in caps if "contract-data" in u]
    log(f"- captured {len(caps)} requests; contract-data: {cd[:3]}")
    for u, s in caps[:30]:
        if "productguide" in u:
            log(f"  {s} {u[:200]}")
    m = re.search(r"productId=(\d+)&hubId=(\d+)", " ".join(cd))
    if not m:
        return
    base = "https://www.ice.com/marketdata/api/productguide/charting"
    st_, hd, body, dt = get(f"{base}/contract-data?productId={m.group(1)}&hubId={m.group(2)}&mode=2")
    rows = json.loads(body)
    log(f"- contract list: {len(rows)}; first 4: " + "; ".join(f"{r.get('marketStrip')} id {r.get('marketId')} last {r.get('lastPrice')} settle {r.get('settlementPrice') if 'settlementPrice' in r else ''}" for r in rows[:4]))
    for r in rows[:2]:
        st_, hd, body, dt = get(f"{base}/data/historical?marketId={r['marketId']}&historicalSpan=3")
        j = json.loads(body)
        bars = j.get("bars") or []
        log(f"  {r.get('marketStrip')}: {len(bars)} bars, first {bars[:1]}, last {bars[-2:]}")


def gen_nem():
    section("NEM generation: next-day actual generation, registration list, rooftop PV")
    for folder in ("https://nemweb.com.au/Reports/Current/Next_Day_Actual_Gen/", "https://nemweb.com.au/Reports/Archive/Next_Day_Actual_Gen/",
                   "https://nemweb.com.au/Reports/Current/ROOFTOP_PV/ACTUAL/", "https://nemweb.com.au/Reports/Archive/ROOFTOP_PV/ACTUAL/"):
        def a(folder=folder):
            st_, hd, body, dt = get(folder)
            files = re.findall(r'href="([^"]+\.zip)"', body.decode("utf-8", "replace"), re.I)
            log(f"- {folder}: {len(files)} zips; first {files[:1]}; last {files[-2:]}")
            if files and "Current" in folder:
                _, _, zb, _ = get(urllib.parse.urljoin(folder, files[-1]))
                z = zipfile.ZipFile(io.BytesIO(zb))
                n = z.namelist()[0]
                raw = z.read(n)
                if n.lower().endswith(".zip"):
                    z = zipfile.ZipFile(io.BytesIO(raw)); n = z.namelist()[0]; raw = z.read(n)
                rows = raw.decode("utf-8", "replace").splitlines()
                log(f"  {n}: {len(zb)} bytes zipped, {len(rows)} rows")
                for r in [r for r in rows if r.startswith("I,")][:3]:
                    log("   " + r[:300])
                for r in [r for r in rows if r.startswith("D,")][:3]:
                    log("   " + r[:300])
                duids = set(r.split(",")[5] for r in rows if r.startswith("D,") and r.count(",") > 6)
                log(f"  distinct values in column 6: {len(duids)}")
        attempt(folder, a)
    for u in ("https://www.aemo.com.au/-/media/files/electricity/nem/participant_information/nem-registration-and-exemption-list.xlsx",
              "https://www.aemo.com.au/-/media/Files/Electricity/NEM/Participant_Information/NEM-Registration-and-Exemption-List.xls",
              "https://aemo.com.au/-/media/files/electricity/nem/participant_information/nem-registration-and-exemption-list.xlsx"):
        def r(u=u):
            st_, hd, body, dt = get(u)
            log(f"- registration list {u.rsplit('/', 1)[1]}: HTTP {st_}, {hd.get('Content-Type')}, {len(body)} bytes")
            if body[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(body))
                sheets = [n for n in z.namelist() if n.startswith("xl/worksheets/")]
                wb = z.read("xl/workbook.xml").decode("utf-8", "replace")
                log("  sheets: " + ", ".join(re.findall(r'<sheet name="([^"]+)"', wb)))
                save("aemo_registration_list.xlsx", body)
        attempt(u, r)


def gen_wem():
    section("WEM generation: facility SCADA and facilities")
    base = "https://data.wa.aemo.com.au/public/public-data/datafiles/"
    for d in ("facility-scada-csv", "facilities", "post-facilities"):
        def a(d=d):
            st_, hd, body, dt = get(base + d + "/")
            items = [i.rstrip("/").rsplit("/", 1)[-1] for i in re.findall(r'href="([^"]+)"', body.decode("utf-8", "replace"), re.I)][1:]
            log(f"- {d}/: {len(items)} entries; first {items[:2]}; last {items[-3:]}")
            files = [i for i in items if re.search(r"\.(csv|json|zip)$", i, re.I)]
            if not files:
                subs = [i for i in items if not re.search(r"\.\w+$", i)]
                if subs:
                    st_, hd, b2, dt = get(base + d + "/" + subs[-1] + "/")
                    files = [d2 for d2 in [i.rstrip("/").rsplit("/", 1)[-1] for i in re.findall(r'href="([^"]+)"', b2.decode("utf-8", "replace"), re.I)] if re.search(r"\.(csv|json|zip)$", d2, re.I)]
                    log(f"  {subs[-1]}/: last files {files[-3:]}")
                    files = [subs[-1] + "/" + f for f in files]
            if files:
                st_, hd, fb, dt = get(base + d + "/" + files[-1])
                if files[-1].lower().endswith(".zip"):
                    z = zipfile.ZipFile(io.BytesIO(fb)); fb = z.read(z.namelist()[0])
                lines = fb.decode("utf-8-sig", "replace").splitlines()
                log(f"  sample {files[-1]} ({len(fb)} bytes, {len(lines)} lines):")
                for ln in lines[:4]:
                    log("   " + ln[:300])
        attempt(d, a)


def gen_nz():
    section("NZ generation: Electricity Authority generation output by plant")
    blob = "https://emidatasets.blob.core.windows.net/publicdata"
    for prefix in ("Datasets/Wholesale/Generation/",):
        def a(prefix=prefix):
            names, marker = [], ""
            for _ in range(10):
                u = f"{blob}?restype=container&comp=list&prefix={urllib.parse.quote(prefix)}&maxresults=5000" + (f"&marker={marker}" if marker else "")
                st_, hd, body, dt = get(u)
                t = body.decode("utf-8", "replace")
                names += re.findall(r"<Name>([^<]+)</Name>", t)
                m = re.search(r"<NextMarker>([^<]*)</NextMarker>", t)
                marker = m.group(1) if m else ""
                if not marker:
                    break
            folders = sorted(set("/".join(n.split("/")[:4]) for n in names))
            log(f"- {prefix}: {len(names)} files; folders: {folders[:20]}")
            gm = [n for n in names if "Generation_MD" in n]
            log(f"  Generation_MD: {len(gm)} files; first {gm[:1]}; last {gm[-3:]}")
            if gm:
                st_, hd, body, dt = get(f"{blob}/{urllib.parse.quote(gm[-1])}", timeout=300)
                lines = body.decode("utf-8", "replace").splitlines()
                log(f"  {gm[-1].rsplit('/', 1)[-1]}: {len(body)} bytes, {len(lines)} lines")
                for ln in lines[:3]:
                    log("   " + ln[:400])
                fuels = sorted(set(l.split(",")[4] for l in lines[1:] if l.count(",") > 6))
                log(f"  fuel codes (column 5): {fuels}")
        attempt(prefix, a)


def gen_sg():
    section("Singapore generation: EMC metered generation by facility type (value 16)")
    base = "https://www.nems.emcsg.com"
    get(base + "/nems-prices")
    for label, params in [("Nov 2026 range", {"value": "16", "fromDate": "2026-11-01", "toDate": "2026-11-30", "tpcValue": "1"}),
                          ("Oct 2026 range", {"value": "16", "fromDate": "2026-10-01", "toDate": "2026-10-31", "tpcValue": "1"}),
                          ("year 2025", {"value": "16", "year": "2025", "tpcValue": "1"})]:
        def a(label=label, params=params):
            st_, hd, body, dt = get(base + "/api/sitecore/DataSync/DataDownload?" + urllib.parse.urlencode(params), headers={"Referer": base + "/nems-prices"})
            t = body.decode("utf-8", "replace")
            lines = t.splitlines()
            log(f"- {label}: HTTP {st_}, {hd.get('Content-Type')}, {len(body)} bytes, {len(lines)} lines")
            if t.lstrip().startswith('"'):
                for ln in lines[:4] + ["..."] + lines[-2:]:
                    log("   " + ln[:300])
        attempt(label, a)


def nem_scada():
    section("NEM unit output: Dispatch SCADA archive and current, sizes")
    for folder in ("https://nemweb.com.au/Reports/Archive/Dispatch_SCADA/", "https://nemweb.com.au/Reports/Current/Dispatch_SCADA/",
                   "https://nemweb.com.au/Reports/Archive/DispatchIS_Reports/", "https://nemweb.com.au/Reports/Current/Daily_Reports/"):
        def a(folder=folder):
            st_, hd, body, dt = get(folder)
            t = body.decode("utf-8", "replace")
            files = re.findall(r'href="([^"]+\.zip)"', t, re.I)
            sizes = re.findall(r'(\d+)\s+<A HREF="[^"]+\.zip"', t, re.I)
            log(f"- {folder}: {len(files)} zips; first {files[:1]}; last {files[-2:]}; sizes of last 3: {sizes[-3:]}")
            if files:
                t0 = time.time()
                _, _, zb, _ = get(urllib.parse.urljoin(folder, files[-1]), timeout=300)
                z = zipfile.ZipFile(io.BytesIO(zb))
                names = z.namelist()
                log(f"  {files[-1].rsplit('/', 1)[-1]}: {len(zb)} bytes, {len(names)} members, {time.time() - t0:.1f}s; first member {names[:1]}")
                raw = z.read(names[0])
                if names[0].lower().endswith(".zip"):
                    z2 = zipfile.ZipFile(io.BytesIO(raw)); raw = z2.read(z2.namelist()[0])
                rows = raw.decode("utf-8", "replace").splitlines()
                tables = sorted(set(",".join(r.split(",")[1:3]) for r in rows if r.startswith("I,")))
                log(f"  tables in first member: {tables[:12]}")
                for r in [r for r in rows if r.startswith("I,")][:2] + [r for r in rows if r.startswith("D,")][:2]:
                    log("   " + r[:250])
        attempt(folder, a)
    # registration list: the generator sheet's columns
    try:
        import openpyxl
        wb = openpyxl.load_workbook(os.path.join(OUT, "aemo_registration_list.xlsx"), read_only=True)
        ws = wb["PU and Scheduled Loads"]
        rows = list(ws.iter_rows(values_only=True))
        log(f"- registration list 'PU and Scheduled Loads': {len(rows)} rows; header: {rows[0]}")
        for r in rows[1:4]:
            log(f"   {r}")
        hdr = [str(h).strip() if h else "" for h in rows[0]]
        for col in ("Fuel Source - Primary", "Fuel Source - Descriptor", "Technology Type - Primary", "Technology Type - Descriptor", "Dispatch Type", "Region"):
            if col in hdr:
                k = hdr.index(col)
                vals = {}
                for r in rows[1:]:
                    vals[r[k]] = vals.get(r[k], 0) + 1
                log(f"  {col}: {sorted(vals.items(), key=lambda kv: -kv[1])[:25]}")
    except Exception as e:  # noqa
        log(f"- registration list read: {type(e).__name__} {e}")


def wa_fac():
    """WA: the facility list and one month of facility output, to build a facility -> fuel mapping by hand."""
    section("WEM facilities and one month of output")
    base = "https://data.wa.aemo.com.au/public/public-data/datafiles/"
    def top():
        st_, hd, body, dt = get(base)
        items = [i.rstrip("/").rsplit("/", 1)[-1] for i in re.findall(r'href="([^"]+)"', body.decode("utf-8", "replace"), re.I)][1:]
        log(f"- datafiles/: {len(items)} folders: {items}")
    attempt("datafiles", top)
    def fac():
        st_, hd, body, dt = get(base + "facilities/")
        files = [i for i in re.findall(r'href="([^"]+\.csv)"', body.decode("utf-8", "replace"), re.I)]
        log(f"- facilities/: {files[-3:]}")
        st_, hd, fb, dt = get(urllib.parse.urljoin(base + "facilities/", files[-1]))
        save("wem_facilities.csv", fb)
        log(f"  saved wem_facilities.csv ({len(fb)} bytes)")
    attempt("facilities", fac)
    def scada():
        import csv
        st_, hd, body, dt = get(base + "facility-scada-csv/")
        files = re.findall(r'href="([^"]+\.csv)"', body.decode("utf-8", "replace"), re.I)
        log(f"- facility-scada-csv/: {len(files)} files; last {files[-2:]}")
        f = files[-2]   # the last complete month
        st_, hd, fb, dt = get(urllib.parse.urljoin(base + "facility-scada-csv/", f), timeout=300)
        rows = list(csv.reader(io.StringIO(fb.decode("utf-8-sig", "replace"))))
        hdr = rows[0]
        log(f"  {f.rsplit('/', 1)[-1]}: {len(fb)} bytes, {len(rows)} rows; header {hdr}")
        for r in rows[1:3]:
            log("   " + ",".join(r)[:250])
        ki = {h: i for i, h in enumerate(hdr)}
        code = next(h for h in hdr if "Facility Code" in h)
        mwh = next((h for h in hdr if "MWh" in h), None)
        mw = next((h for h in hdr if "Quantity" in h or "MW" in h), None)
        agg = {}
        for r in rows[1:]:
            if len(r) < len(hdr):
                continue
            a = agg.setdefault(r[ki[code]], [0.0, 0.0, 0.0, 0])
            e = float(r[ki[mwh]] or 0) if mwh else 0.0
            a[0] += max(e, 0); a[1] += min(e, 0); a[2] = max(a[2], e); a[3] += 1
        out = "facility,mwh_pos,mwh_neg,max_interval_mwh,intervals\n" + "".join(f"{k},{v[0]:.1f},{v[1]:.1f},{v[2]:.2f},{v[3]}\n" for k, v in sorted(agg.items(), key=lambda kv: -kv[1][0]))
        save("wem_facility_energy.csv", out.encode())
        log(f"  {len(agg)} facilities; total {sum(v[0] for v in agg.values()) / 1000:.0f} GWh; saved wem_facility_energy.csv (energy column {mwh!r}, MW column {mw!r})")
    attempt("facility-scada", scada)


def wa_dpv():
    section("WEM rooftop solar estimates")
    base = "https://data.wa.aemo.com.au/public/public-data/datafiles/"
    for d in ("estimated-dpv-csv", "distributed-pv", "operational-demand-withdrawal-csv"):
        def a(d=d):
            st_, hd, body, dt = get(base + d + "/")
            items = [i.rstrip("/").rsplit("/", 1)[-1] for i in re.findall(r'href="([^"]+)"', body.decode("utf-8", "replace"), re.I)][1:]
            log(f"- {d}/: {len(items)} entries; first {items[:3]}; last {items[-3:]}")
            files = [i for i in re.findall(r'href="([^"]+)"', body.decode("utf-8", "replace"), re.I) if re.search(r"\.(csv|json|zip)$", i, re.I)]
            if not files:
                subs = [i for i in re.findall(r'href="([^"]+)"', body.decode("utf-8", "replace"), re.I)[1:] if i.endswith("/")]
                if subs:
                    st_, hd, b2, dt = get(urllib.parse.urljoin(base + d + "/", subs[-1]))
                    files = [urllib.parse.urljoin(subs[-1], i) for i in re.findall(r'href="([^"]+)"', b2.decode("utf-8", "replace"), re.I) if re.search(r"\.(csv|json|zip)$", i, re.I)]
                    log(f"  {subs[-1]}: {len(files)} files; last {files[-3:]}")
            if files:
                st_, hd, fb, dt = get(urllib.parse.urljoin(base + d + "/", files[-1]), timeout=300)
                if files[-1].lower().endswith(".zip"):
                    z = zipfile.ZipFile(io.BytesIO(fb)); fb = z.read(z.namelist()[0])
                lines = fb.decode("utf-8-sig", "replace").splitlines()
                log(f"  sample {files[-1].rsplit('/', 1)[-1]} ({len(fb)} bytes, {len(lines)} lines):")
                for ln in lines[:5] + lines[-2:]:
                    log("   " + ln[:300])
        attempt(d, a)


# ---------------------------------------------------------------- China: can a runner see daily spot prices?
CN_SITES = [
    # (label, url) - power exchange centres and their trading platforms; several hosts are guesses, checked here
    ("Guangzhou PX (Southern region)", "https://www.gzpec.cn/"),
    ("Guangzhou PX trading platform", "https://pmos.gzpec.cn/"),
    ("Guangdong PX", "https://pm.gd.csg.cn/"),
    ("Kunming PX (Yunnan)", "https://www.kmpex.com/"),
    ("Beijing PX (State Grid, inter-provincial)", "https://pmos.sgcc.com.cn/"),
    ("Shanxi trading platform", "https://pmos.sx.sgcc.com.cn/"),
    ("Shandong trading platform", "https://pmos.sd.sgcc.com.cn/"),
    ("Gansu trading platform", "https://pmos.gs.sgcc.com.cn/"),
    ("Western Inner Mongolia PX", "https://www.impec.com.cn/"),
]
CN_DISCOVER = ["广州电力交易中心 官网", "广东电力交易中心 官网", "北京电力交易中心 官网", "山西电力交易中心 现货 出清价格",
               "山东电力交易中心 现货 日前 价格", "电力现货 出清价格 公众信息 信息披露平台", "南方区域电力市场 现货 日前均价 每日"]
CN_KEY = re.compile(r"信息披露|现货|出清|价格|电价|市场运行|数据|公示|公告|披露")


def cn_discover():
    section("China: where are the exchanges? (Bing)")
    for q in CN_DISCOVER:
        def a(q=q):
            st_, hd, body, dt = get("https://cn.bing.com/search?q=" + urllib.parse.quote(q) + "&ensearch=0", timeout=30,
                                    headers={"Accept-Language": "zh-CN,zh;q=0.9", "Accept": "text/html"})
            t = body.decode("utf-8", "replace")
            hits = re.findall(r'<h2[^>]*><a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', t)
            log(f"- {q}: " + " | ".join(f"{html.unescape(re.sub('<[^>]+>', '', ti))[:40]} <{u[:90]}>" for u, ti in hits[:6]))
        attempt(q, a)


def cn_sites():
    section("China: exchange sites from a GitHub runner")
    import socket
    from playwright.sync_api import sync_playwright
    caps_all = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000}, locale="zh-CN", ignore_https_errors=True)
        for label, url in CN_SITES:
            host = urllib.parse.urlparse(url).hostname
            try:
                ip = socket.getaddrinfo(host, 443)[0][4][0]
            except Exception as e:  # noqa
                log(f"- {label} {url}: DNS failed ({e})")
                continue
            caps = []
            pg = ctx.new_page()

            def on_resp(r, caps=caps):
                if r.request.resource_type in ("xhr", "fetch"):
                    try:
                        ct = r.headers.get("content-type", "")
                        body = r.text()[:400] if ("json" in ct or "text" in ct) else ""
                    except Exception:  # noqa
                        body, ct = "", ""
                    caps.append({"url": r.url, "status": r.status, "type": ct, "body": body})
            pg.on("response", on_resp)
            t0 = time.time()
            try:
                resp = pg.goto(url, wait_until="domcontentloaded", timeout=35000)
                try:
                    pg.wait_for_load_state("networkidle", timeout=12000)
                except Exception:  # noqa
                    pass
                title = pg.title()
                text = pg.inner_text("body")[:100000] if pg.query_selector("body") else ""
                links = pg.eval_on_selector_all("a", "els => els.map(e => [e.innerText.trim().slice(0, 30), e.href]).filter(x => x[1])")
                log(f"- {label} {url} ({ip}): HTTP {resp.status if resp else '?'} -> {pg.url[:100]} in {time.time() - t0:.1f}s; "
                    f"title {title[:60]!r}; text {len(text)} chars; {len(caps)} XHR")
                log("  text: " + re.sub(r"\s+", " ", text)[:400])
                keyl = [(t, h) for t, h in links if t and CN_KEY.search(t)]
                log(f"  {len(links)} links, {len(keyl)} on prices/disclosure: " + " | ".join(f"{t} <{h[:90]}>" for t, h in keyl[:14]))
                login = bool(re.search(r"登录|用户名|密码|验证码", text))
                log(f"  login words on page: {login}")
                for c in caps[:12]:
                    log(f"  XHR {c['status']} {c['url'][:140]} {c['type'][:30]} {c['body'][:160]!r}")
                # one level down: the price/disclosure links on the same site
                seen = set()
                for t, h in keyl:
                    if len(seen) >= 4 or h in seen or not h.startswith("http") or urllib.parse.urlparse(h).hostname.split(".")[-2:] != host.split(".")[-2:]:
                        continue
                    seen.add(h)
                    n0 = len(caps)
                    try:
                        r2 = pg.goto(h, wait_until="domcontentloaded", timeout=25000)
                        try:
                            pg.wait_for_load_state("networkidle", timeout=8000)
                        except Exception:  # noqa
                            pass
                        tx = pg.inner_text("body")[:50000] if pg.query_selector("body") else ""
                        log(f"  > {t} {h[:110]}: HTTP {r2.status if r2 else '?'} -> {pg.url[:90]}; text {len(tx)}; "
                            f"login words {bool(re.search(r'登录|用户名|密码|验证码', tx))}; " + re.sub(r"\s+", " ", tx)[:300])
                        for c in caps[n0:n0 + 8]:
                            log(f"    XHR {c['status']} {c['url'][:140]} {c['type'][:30]} {c['body'][:200]!r}")
                    except Exception as e:  # noqa
                        log(f"  > {t} {h[:110]}: FAILED {type(e).__name__}: {str(e)[:150]}")
            except Exception as e:  # noqa
                log(f"- {label} {url} ({ip}): FAILED after {time.time() - t0:.1f}s {type(e).__name__}: {str(e)[:200]}")
            caps_all[label] = caps
            pg.close()
        b.close()
    save("china_xhr.json", json.dumps(caps_all, ensure_ascii=False, indent=1).encode())


def cn_explore():
    """Round 2: open the public disclosure pages found in round 1 and click through to spot prices, logging the data requests."""
    section("China round 2: public disclosure pages")
    from playwright.sync_api import sync_playwright
    PAGES = [
        ("Southern region disclosure (DMZ)", "https://ifdl.poweremarket.com/supt/sr/dmz/mm/info/infoDisclosureAppMain.html?exchangeCode=",
         ["现货", "出清", "价格", "电价", "日前", "实时", "市场运行", "公众信息"]),
        ("Southern spot trading system", "https://spot.poweremarket.com/uptspot", ["信息", "披露", "现货", "价格"]),
        ("Beijing PX platform", "https://pmos.sgcc.com.cn/#/outNet", ["信息披露", "现货", "出清", "价格", "公众"]),
        ("Shanxi platform", "https://pmos.sx.sgcc.com.cn/#/outNet", ["信息披露", "现货", "出清", "价格", "公众"]),
        ("Shandong platform", "https://pmos.sd.sgcc.com.cn/#/outNet", ["信息披露", "现货", "出清", "价格"]),
        ("Gansu platform", "https://pmos.gs.sgcc.com.cn/#/outNet", ["信息披露", "现货", "出清", "价格"]),
        ("Guangdong PX", "https://pm.gd.csg.cn/", ["信息披露", "现货", "价格"]),
    ]
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1500, "height": 1100}, locale="zh-CN", ignore_https_errors=True)
        for label, url, words in PAGES:
            caps = []
            pg = ctx.new_page()

            def on_resp(r, caps=caps):
                if r.request.resource_type in ("xhr", "fetch"):
                    try:
                        ct = r.headers.get("content-type", "")
                        body = r.text()[:1500] if ("json" in ct or "text" in ct or "xml" in ct) else ""
                    except Exception:  # noqa
                        body, ct = "", ""
                    caps.append({"url": r.url, "method": r.request.method, "post": (r.request.post_data or "")[:400],
                                 "status": r.status, "type": ct, "body": body})
            pg.on("response", on_resp)
            t0 = time.time()
            try:
                resp = pg.goto(url, wait_until="domcontentloaded", timeout=90000)
                try:
                    pg.wait_for_load_state("networkidle", timeout=15000)
                except Exception:  # noqa
                    pass
                text = pg.inner_text("body") if pg.query_selector("body") else ""
                log(f"- {label}: HTTP {resp.status if resp else '?'} -> {pg.url[:110]} in {time.time() - t0:.1f}s; text {len(text)}; "
                    f"login words {bool(re.search(r'登录|用户名|密码|验证码', text))}")
                log("  text: " + re.sub(r"\s+", " ", text)[:700])
                for c in caps:
                    if "json" in c["type"]:
                        log(f"  XHR {c['method']} {c['status']} {c['url'][:150]} {c['post'][:120]!r} -> {c['body'][:220]!r}")
                clicked = []
                for w in words:
                    if len(clicked) >= 6:
                        break
                    els = pg.get_by_text(re.compile(w))
                    try:
                        n = els.count()
                    except Exception:  # noqa
                        n = 0
                    for i in range(min(n, 3)):
                        el = els.nth(i)
                        try:
                            t = el.inner_text(timeout=2000).strip()[:40]
                        except Exception:  # noqa
                            continue
                        if not t or t in clicked or len(t) > 30:
                            continue
                        n0 = len(caps)
                        try:
                            with ctx.expect_page(timeout=4000) as newp:
                                el.click(timeout=4000)
                            tgt = newp.value
                            tgt.on("response", on_resp)
                            try:
                                tgt.wait_for_load_state("networkidle", timeout=15000)
                            except Exception:  # noqa
                                pass
                        except Exception:  # noqa
                            tgt = pg
                            pg.wait_for_timeout(5000)
                        clicked.append(t)
                        tx = tgt.inner_text("body") if tgt.query_selector("body") else ""
                        log(f"  click {t!r} -> {tgt.url[:110]}; text {len(tx)}; login words {bool(re.search(r'登录|用户名|密码|验证码', tx))}; "
                            + re.sub(r"\s+", " ", tx)[:500])
                        for c in caps[n0:n0 + 12]:
                            if "json" in c["type"] or "text/plain" in c["type"]:
                                log(f"    XHR {c['method']} {c['status']} {c['url'][:150]} {c['post'][:160]!r} -> {c['body'][:300]!r}")
                        if tgt is not pg:
                            tgt.close()
            except Exception as e:  # noqa
                log(f"- {label}: FAILED after {time.time() - t0:.1f}s {type(e).__name__}: {str(e)[:200]}")
            out[label] = caps
            pg.close()
        b.close()
    save("china_xhr2.json", json.dumps(out, ensure_ascii=False, indent=1).encode())
    section("China round 2: plain HTTP to the hosts that timed out in a browser")
    for u in ("https://pm.gd.csg.cn/", "https://pmos.sd.sgcc.com.cn/", "https://pmos.gs.sgcc.com.cn/", "https://www.kmpex.com/"):
        def a(u=u):
            st_, hd, body, dt = get(u, timeout=60, headers={"Accept": "text/html", "Accept-Language": "zh-CN"})
            log(f"- {u}: HTTP {st_} in {dt:.1f}s, {len(body)} bytes: " + re.sub(r"\s+", " ", body.decode("utf-8", "replace"))[:200])
        attempt(u, a)


def cn_stategrid():
    """Round 3: the State Grid platforms' public disclosure section: is there a spot price page without a login?"""
    section("China round 3: State Grid public disclosure (Shanxi, Beijing)")
    from playwright.sync_api import sync_playwright
    PUB = "/pxf-settlement-outnetpub/#/pxf-settlement-outnetpub/columnHomeLeftMenuNew"
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1500, "height": 1100}, locale="zh-CN", ignore_https_errors=True)
        for label, host in (("Shanxi", "https://pmos.sx.sgcc.com.cn"), ("Beijing", "https://pmos.sgcc.com.cn")):
            caps = []
            pg = ctx.new_page()

            def on_resp(r, caps=caps):
                if r.request.resource_type in ("xhr", "fetch"):
                    try:
                        body = r.text()[:200000]
                    except Exception:  # noqa
                        body = ""
                    caps.append({"url": r.url, "post": (r.request.post_data or "")[:300], "status": r.status, "body": body})
            pg.on("response", on_resp)
            try:
                pg.goto(host + "/#/outNet", wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(4000)
                pg.goto(host + PUB, wait_until="domcontentloaded", timeout=60000)
                try:
                    pg.wait_for_load_state("networkidle", timeout=15000)
                except Exception:  # noqa
                    pass
                pg.wait_for_timeout(3000)
                log(f"- {label}: {pg.url[:120]}")
                # the automation notice, if the notice list carries it
                for c in caps:
                    if "getTzggFwznDatas" in c["url"] and "自动化" in c["body"]:
                        try:
                            for it in json.loads(c["body"])["data"]["data"]["list"]:
                                if "自动化" in it.get("title", ""):
                                    log(f"  NOTICE {it.get('title')}: " + re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", it.get("content") or "")))[:1500])
                        except Exception as e:  # noqa
                            log(f"  notice parse failed: {e}")
                for top in ("市场运营", "信息披露", "综合查询"):
                    el = pg.get_by_text(top, exact=True)
                    if el.count() == 0:
                        continue
                    n0 = len(caps)
                    try:
                        el.first.click(timeout=5000)
                    except Exception as e:  # noqa
                        log(f"  click {top} failed: {e}")
                        continue
                    pg.wait_for_timeout(5000)
                    tx = pg.inner_text("body")
                    log(f"  click {top!r}: text {len(tx)}: " + re.sub(r"\s+", " ", tx)[:1500])
                    for c in caps[n0:n0 + 10]:
                        if "sso/token" in c["url"] or "security" in c["url"]:
                            continue
                        log(f"    XHR {c['status']} {c['url'][:140]} {c['post'][:100]!r} -> {c['body'][:400]!r}")
                    # spot-price items under it
                    tried = 0
                    for w in ("现货", "出清", "电价", "价格", "日前", "实时", "运行"):
                        items = pg.get_by_text(re.compile(w))
                        for i in range(min(items.count(), 4)):
                            if tried >= 8:
                                break
                            it = items.nth(i)
                            try:
                                t = it.inner_text(timeout=1500).strip()
                            except Exception:  # noqa
                                continue
                            if not t or len(t) > 40:
                                continue
                            tried += 1
                            n1 = len(caps)
                            try:
                                it.click(timeout=4000)
                            except Exception:  # noqa
                                continue
                            pg.wait_for_timeout(5000)
                            tx2 = pg.inner_text("body")
                            log(f"    > {t!r}: text {len(tx2)}; login words {bool(re.search(r'请登录|用户名|密码|验证码', tx2))}: "
                                + re.sub(r"\s+", " ", tx2)[:900])
                            for c in caps[n1:n1 + 8]:
                                if "sso/token" in c["url"] or "security" in c["url"] or "insertMenuRecord" in c["url"]:
                                    continue
                                log(f"      XHR {c['status']} {c['url'][:140]} {c['post'][:120]!r} -> {c['body'][:500]!r}")
                    break
            except Exception as e:  # noqa
                log(f"- {label}: FAILED {type(e).__name__}: {str(e)[:200]}")
            out[label] = [{k: (v[:3000] if isinstance(v, str) else v) for k, v in c.items()} for c in caps]
            pg.close()
        b.close()
    save("china_xhr3.json", json.dumps(out, ensure_ascii=False, indent=1).encode())


def jkm_modes():
    """Does ICE's public chart list the JKM contract that is in its pricing period (e.g. Jan27 in early December)?"""
    section("JKM: ICE contract lists by mode")
    base = "https://www.ice.com/marketdata/api/productguide/charting"
    seen = {}
    for mode in range(0, 7):
        def a(mode=mode):
            st_, hd, body, dt = get(f"{base}/contract-data?productId=4172&hubId=7903&mode={mode}", timeout=30)
            rows = json.loads(body)
            log(f"- mode {mode}: {len(rows)} contracts: " + ", ".join(f"{r.get('marketStrip')} ({r.get('marketId')}, last {r.get('lastPrice')}, "
                                                                      f"settle {r.get('settlementPrice', r.get('settlement'))})" for r in rows[:8]))
            for r in rows:
                seen[r.get("marketStrip")] = r.get("marketId")
            if rows:
                log("  keys: " + ", ".join(sorted(rows[0].keys())))
        attempt(f"mode {mode}", a)
    for strip in ("Dec26", "Jan27"):
        mid = seen.get(strip)
        if not mid:
            log(f"- {strip}: not listed in any mode")
            continue
        def b(mid=mid, strip=strip):
            st_, hd, body, dt = get(f"{base}/data/historical?marketId={mid}&historicalSpan=1", timeout=30)
            bars = json.loads(body).get("bars") or []
            log(f"- {strip} ({mid}): {len(bars)} bars, last 12: {bars[-12:]}")
        attempt(strip, b)
    # the product page's own data endpoint, in case it carries the expiring month
    def c():
        st_, hd, body, dt = get("https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=4172&hubId=7903", timeout=30)
        rows = json.loads(body)
        log(f"- no mode: {len(rows)} contracts: " + ", ".join(f"{r.get('marketStrip')} ({r.get('marketId')})" for r in rows[:8]))
    attempt("no mode", c)


# ---------------------------------------------------------------- Japan: area supply-demand actuals (generation by source)
JP_PORTALS = [
    ("Hokkaido", ["https://denkiyoho.hepco.co.jp/area_download.html", "https://denkiyoho.hepco.co.jp/"]),
    ("Tohoku", ["https://setsuden.nw.tohoku-epco.co.jp/download.html", "https://setsuden.nw.tohoku-epco.co.jp/graph.html"]),
    ("Tokyo", ["https://www.tepco.co.jp/forecast/html/area_jukyu-j.html"]),
    ("Chubu", ["https://powergrid.chuden.co.jp/denkiyoho/"]),
    ("Hokuriku", ["https://www.rikuden.co.jp/nw/denki-yoho/index.html"]),
    ("Kansai", ["https://www.kansai-td.co.jp/denkiyoho/index.html"]),
    ("Chugoku", ["https://www.energia.co.jp/nw/jukyuu/"]),
    ("Shikoku", ["https://www.yonden.co.jp/nw/denkiyoho/index.html"]),
    ("Kyushu", ["https://www.kyuden.co.jp/td_power_usages/pc.html"]),
]
JP_PAGE = re.compile(r"需給実績|jukyu|juyo|jyukyu|download|ダウンロード|実績|eria|area", re.I)
JP_FILE = re.compile(r"\.(csv|zip|xlsx?)(\?|$)", re.I)


def jp_text(body):
    for enc in ("utf-8", "cp932"):
        try:
            return body.decode(enc)
        except UnicodeDecodeError:
            pass
    return body.decode("utf-8", "replace")


def jp_links(base, html_):
    out = []
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html_, re.I | re.S):
        txt = html.unescape(re.sub(r"<[^>]+>|\s+", " ", m.group(2))).strip()
        out.append((urllib.parse.urljoin(base, m.group(1).strip()), txt))
    return out


def jp_gen():
    section("Japan: area supply-demand actuals (エリア需給実績) at the nine grid companies")
    for area, starts in JP_PORTALS:
        files, seen, queue = {}, set(), [(u, 0) for u in starts]
        host = urllib.parse.urlparse(starts[0]).hostname
        pages = 0
        while queue and pages < 14:
            url, depth = queue.pop(0)
            if url in seen:
                continue
            seen.add(url)
            try:
                st_, hd, body, dt = get(url, timeout=40, headers={"Accept": "text/html", "Accept-Language": "ja,en;q=0.5"})
            except Exception as e:  # noqa
                log(f"- {area}: {url} FAILED {type(e).__name__}: {str(e)[:120]}")
                continue
            pages += 1
            t = jp_text(body)
            title = re.search(r"<title>(.*?)</title>", t, re.I | re.S)
            links = jp_links(url, t)
            log(f"- {area}: {url} HTTP {st_} {len(body)} bytes, title {html.unescape(title.group(1)).strip()[:50] if title else ''!r}, {len(links)} links")
            for u, txt in links:
                if JP_FILE.search(u):
                    files.setdefault(u, txt)
                elif depth < 2 and urllib.parse.urlparse(u).hostname == host and (JP_PAGE.search(u) or JP_PAGE.search(txt)) and u not in seen:
                    queue.append((u, depth + 1))
        cand = sorted(files.items(), key=lambda kv: (not re.search(r"需給実績|jukyu|eria_jukyu|area_jukyu|jyukyu", kv[0] + kv[1], re.I),
                                                     not re.search(r"2026|202611|202612|2025", kv[0] + kv[1]), kv[0]))
        log(f"  {area}: {len(files)} file links; first 12: " + " | ".join(f"{t[:24]} <{u[-70:]}>" for u, t in cand[:12]))
        for u, txt in cand[:2]:
            def a(u=u):
                st_, hd, fb, dt = get(u, timeout=90)
                if u.lower().split("?")[0].endswith(".zip"):
                    z = zipfile.ZipFile(io.BytesIO(fb))
                    names = z.namelist()
                    log(f"  {u[-70:]}: zip {len(fb)} bytes, {len(names)} files: {names[:4]}")
                    fb = z.read(names[-1])
                tx = jp_text(fb)
                lines = tx.splitlines()
                log(f"  {u[-70:]}: {len(fb)} bytes, {len(lines)} lines; head:")
                for ln in lines[:4]:
                    log("    " + ln[:330])
                log("    ... " + (lines[-1][:200] if lines else ""))
            attempt(u, a)


JP_START2 = {
    "Hokkaido": ["https://denkiyoho.hepco.co.jp/area_download.html"],
    "Tohoku": ["https://setsuden.nw.tohoku-epco.co.jp/download.html"],
    "Tokyo": ["https://www.tepco.co.jp/forecast/html/area_jukyu-j.html", "https://www.tepco.co.jp/forecast/index-j.html"],
    "Chubu": ["https://powergrid.chuden.co.jp/denkiyoho/"],
    "Hokuriku": ["https://www.rikuden.co.jp/nw/denki-yoho/index.html"],
    "Kansai": ["https://www.kansai-td.co.jp/denkiyoho/area-performance/index.html", "https://www.kansai-td.co.jp/denkiyoho/index.html"],
    "Chugoku": ["https://www.energia.co.jp/nw/jukyuu/"],
    "Shikoku": ["https://www.yonden.co.jp/nw/denkiyoho/index.html"],
    "Kyushu": ["https://www.kyuden.co.jp/td_power_usages/pc.html"],
}


def jp_gen2():
    """Round 2: render each grid company's pages in a browser (some lists are built by script, Tokyo refuses plain requests)
    and list every link to a monthly area supply-demand file (eria_jukyu_YYYYMM_NN.csv or similar)."""
    section("Japan round 2: every area supply-demand file link, rendered in a browser")
    from playwright.sync_api import sync_playwright
    found = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000}, locale="ja-JP")
        for area, starts in JP_START2.items():
            pg = ctx.new_page()
            seen, queue, files = set(), [(u, 0) for u in starts], {}
            host = urllib.parse.urlparse(starts[0]).hostname
            n = 0
            while queue and n < 10:
                url, depth = queue.pop(0)
                if url in seen:
                    continue
                seen.add(url)
                try:
                    r = pg.goto(url, wait_until="domcontentloaded", timeout=40000)
                    try:
                        pg.wait_for_load_state("networkidle", timeout=8000)
                    except Exception:  # noqa
                        pass
                    n += 1
                    links = pg.eval_on_selector_all("a", "els => els.map(e => [e.href, (e.innerText || '').trim().slice(0, 30)])")
                    log(f"- {area}: {url[:100]} HTTP {r.status if r else '?'}; {len(links)} links")
                except Exception as e:  # noqa
                    log(f"- {area}: {url[:100]} FAILED {type(e).__name__}: {str(e)[:120]}")
                    continue
                for h, t in links:
                    if not h:
                        continue
                    if JP_FILE.search(h):
                        files.setdefault(h, t)
                    elif depth < 1 and urllib.parse.urlparse(h).hostname == host and (JP_PAGE.search(h) or JP_PAGE.search(t)):
                        queue.append((h, depth + 1))
            jk = sorted(u for u in files if re.search(r"eria|jukyu|jyukyu", u, re.I))
            log(f"  {area}: {len(files)} file links, {len(jk)} supply-demand ones:")
            for u in jk[:60]:
                log(f"    {u}")
            found[area] = jk
            pg.close()
        # Tokyo: try the CSV the page names, through the browser context (keeps cookies and referrer)
        for u in [x for x in found.get("Tokyo", []) if "2026" in x][:1]:
            try:
                resp = ctx.request.get(u, headers={"Referer": "https://www.tepco.co.jp/forecast/html/area_jukyu-j.html"})
                body = resp.body()
                log(f"  Tokyo via browser: {u[-60:]} HTTP {resp.status}, {len(body)} bytes: " + jp_text(body).splitlines()[1][:200] if len(body) > 50 else "")
            except Exception as e:  # noqa
                log(f"  Tokyo via browser failed: {e}")
        b.close()
    # one 2024 and one 2026 file per area, plain requests, to check the columns stay the same
    for area, urls in found.items():
        for want in ("202404", "202612"):
            u = next((x for x in urls if want in x), None)
            if not u:
                continue
            def a(u=u, area=area):
                st_, hd, fb, dt = get(u, timeout=60, headers={"Referer": JP_START2[area][0]})
                lines = jp_text(fb).splitlines()
                hdr = next((ln for ln in lines[:4] if "DATE" in ln.upper() or "年月日" in ln), lines[1] if len(lines) > 1 else "")
                log(f"  {area} {u[-40:]}: HTTP {st_}, {len(lines)} lines; header: {hdr[:260]}; first: {lines[min(2, len(lines) - 1)][:120]}")
            attempt(f"{area} {want}", a)


def jp_gen3():
    """Round 3: the areas without monthly files found yet (Hokkaido, Chubu, Hokuriku history, Chugoku, Shikoku history),
    and the time convention (Kyushu's first slot is labelled 0:30)."""
    section("Japan round 3: missing areas and time labels")
    def show(label, u, ref, n=3):
        def a():
            st_, hd, fb, dt = get(u, timeout=60, headers={"Referer": ref})
            lines = jp_text(fb).splitlines()
            log(f"- {label} {u}: HTTP {st_}, {len(fb)} bytes, {len(lines)} lines")
            for ln in lines[:n + 2]:
                log("    " + ln[:240])
            for ln in lines[-2:]:
                log("    ... " + ln[:240])
        attempt(f"{label} {u}", a)
    # guessed monthly names, same pattern as the other areas
    for label, ref, urls in [
        ("Hokkaido", "https://denkiyoho.hepco.co.jp/area_jukyu_download.html",
         ["https://denkiyoho.hepco.co.jp/area/data/eria_jukyu_202404_01.csv", "https://denkiyoho.hepco.co.jp/area/data/20240401_hokkaido_jukyu.csv",
          "https://denkiyoho.hepco.co.jp/area/data/20261201_hokkaido_jukyu.csv"]),
        ("Chubu", "https://powergrid.chuden.co.jp/denkiyoho/",
         ["https://powergrid.chuden.co.jp/denki_yoho_content_data/eria_jukyu_202404_04.csv",
          "https://powergrid.chuden.co.jp/denki_yoho_content_data/download_csv/eria_jukyu_202404_04.csv"]),
        ("Hokuriku", "https://www.rikuden.co.jp/nw/denki-yoho/index.html",
         ["https://www.rikuden.co.jp/nw/denki-yoho/csv/eria_jukyu_202404_05.csv", "https://www.rikuden.co.jp/nw_jyukyudata/attach/jukyu_hokuriku_202504.csv"]),
        ("Shikoku", "https://www.yonden.co.jp/nw/denkiyoho/supply_demand/download.html",
         ["https://www.yonden.co.jp/nw/supply_demand/csv/eria_jukyu_202404_08.csv", "https://www.yonden.co.jp/nw/supply_demand/csv/eria_jukyu_202611_08.csv"]),
        ("Chugoku", "https://www.energia.co.jp/nw/jukyuu/eria_jukyu.html",
         ["https://www.energia.co.jp/nw/jukyuu/sys/eria_jukyu_202404_07.csv", "https://www.energia.co.jp/nw/jukyuu/csv/eria_jukyu_202404_07.csv"]),
        ("Kyushu", "https://www.kyuden.co.jp/td_area_jukyu/jukyu.html", ["https://www.kyuden.co.jp/td_area_jukyu/csv/eria_jukyu_202611_09.csv"]),
        ("Tokyo", "https://www.tepco.co.jp/forecast/html/area_jukyu-j.html", ["https://www.tepco.co.jp/forecast/html/images/eria_jukyu_202611_03.csv"]),
    ]:
        for u in urls:
            show(label, u, ref)
    # pages whose lists are built by script: links and data requests
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, locale="ja-JP")
        for label, url in [("Chugoku", "https://www.energia.co.jp/nw/jukyuu/eria_jukyu.html"),
                           ("Chugoku", "https://www.energia.co.jp/nw/jukyuu/download_jukyu.html"),
                           ("Chubu", "https://powergrid.chuden.co.jp/denkiyoho/"),
                           ("Hokkaido", "https://denkiyoho.hepco.co.jp/area_jukyu_download.html"),
                           ("Shikoku", "https://www.yonden.co.jp/nw/denkiyoho/supply_demand/download.html"),
                           ("Hokuriku", "https://www.rikuden.co.jp/nw/denki-yoho/results_jyukyu.html")]:
            reqs = []
            pg = ctx.new_page()
            pg.on("request", lambda r, reqs=reqs: reqs.append(r.url) if r.resource_type in ("xhr", "fetch", "document", "other") else None)
            try:
                pg.goto(url, wait_until="domcontentloaded", timeout=40000)
                try:
                    pg.wait_for_load_state("networkidle", timeout=10000)
                except Exception:  # noqa
                    pass
                links = pg.eval_on_selector_all("a, [onclick], option", "els => els.map(e => [e.href || e.getAttribute('onclick') || e.value || '', (e.innerText || '').trim().slice(0, 24)])")
                frames = [f.url for f in pg.frames]
                txt = re.sub(r"\s+", " ", pg.inner_text("body"))[:500]
                log(f"- {label} {url}: {len(links)} links/options, frames {frames[:4]}; text: {txt}")
                hits = [(h, t) for h, t in links if re.search(r"csv|jukyu|jyukyu|eria|xlsx|zip|ダウンロード|需給", h + t, re.I)]
                for h, t in hits[:40]:
                    log(f"    {t!r} -> {h[:160]}")
                for r in reqs[:25]:
                    if not re.search(r"\.(js|css|png|jpg|gif|svg|woff2?)(\?|$)", r):
                        log(f"    request {r[:160]}")
            except Exception as e:  # noqa
                log(f"- {label} {url}: FAILED {type(e).__name__}: {str(e)[:150]}")
            pg.close()
        b.close()


def jp_gen4():
    """Round 4: Hokkaido's fuel-type actuals page and Chubu's monthly files."""
    section("Japan round 4: Hokkaido and Chubu")
    def a():
        st_, hd, body, dt = get("https://denkiyoho.hepco.co.jp/supply_demand_results.html", timeout=40)
        t = jp_text(body)
        links = jp_links("https://denkiyoho.hepco.co.jp/supply_demand_results.html", t)
        log(f"- Hokkaido supply_demand_results.html: {len(links)} links")
        for u, txt in links:
            if JP_FILE.search(u) or "csv" in u.lower():
                log(f"    {txt[:30]!r} -> {u}")
        log("  text: " + re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:700])
        f = [u for u, txt in links if JP_FILE.search(u)]
        for u in [x for x in f if "2024" in x][:1] + f[-1:]:
            st_, hd, fb, dt = get(u, timeout=60, headers={"Referer": "https://denkiyoho.hepco.co.jp/supply_demand_results.html"})
            if u.lower().endswith(".zip"):
                z = zipfile.ZipFile(io.BytesIO(fb)); log(f"    zip {u}: {z.namelist()[:6]}"); fb = z.read(z.namelist()[0])
            lines = jp_text(fb).splitlines()
            log(f"    {u}: {len(lines)} lines")
            for ln in lines[:4] + lines[-1:]:
                log("      " + ln[:240])
    attempt("Hokkaido", a)
    def b():
        st_, hd, body, dt = get("https://powergrid.chuden.co.jp/denkiyoho/resource/php/getFilesInfo.php", timeout=40,
                                headers={"Referer": "https://powergrid.chuden.co.jp/denkiyoho/", "Accept": "application/json"})
        t = jp_text(body)
        log(f"- Chubu getFilesInfo.php: {len(body)} bytes: {t[:1500]}")
        names = re.findall(r'[\w/.-]*(?:eria|jukyu|jyukyu)[\w/.-]*\.csv', t, re.I)
        log(f"  supply-demand names in it: {names[:30]}")
    attempt("Chubu files info", b)
    def c():
        st_, hd, fb, dt = get("https://powergrid.chuden.co.jp/denki_yoho_content_data/download_csv/202404_power_usage.zip", timeout=60,
                              headers={"Referer": "https://powergrid.chuden.co.jp/denkiyoho/"})
        z = zipfile.ZipFile(io.BytesIO(fb))
        log(f"- Chubu 202404_power_usage.zip: {z.namelist()[:8]} ({len(z.namelist())} files)")
        lines = jp_text(z.read(z.namelist()[0])).splitlines()
        for ln in lines[:6]:
            log("    " + ln[:240])
    attempt("Chubu zip", c)
    for u in ("https://powergrid.chuden.co.jp/denkiyoho/resource/php/getCsv.php?file=eria_jukyu_202404_04.csv",
              "https://powergrid.chuden.co.jp/denki_yoho_content_data/eria_jukyu_202612_04.csv",
              "https://powergrid.chuden.co.jp/denkiyoho/csv/eria_jukyu_202404_04.csv"):
        def d(u=u):
            st_, hd, fb, dt = get(u, timeout=40, headers={"Referer": "https://powergrid.chuden.co.jp/denkiyoho/"})
            lines = jp_text(fb).splitlines()
            log(f"- Chubu {u}: HTTP {st_}, {len(lines)} lines: " + " | ".join(ln[:160] for ln in lines[:3]))
        attempt(u, d)


def jp_gen5():
    section("Japan round 5: Chubu's file index, Hokkaido's archive")
    def a():
        st_, hd, body, dt = get("https://powergrid.chuden.co.jp/denkiyoho/resource/php/getFilesInfo.php", timeout=40,
                                headers={"Referer": "https://powergrid.chuden.co.jp/denkiyoho/", "Accept": "application/json"})
        items = json.loads(body)
        cats = {}
        for it in items:
            cats.setdefault(it.get("category"), []).append(it)
        for c, its in cats.items():
            log(f"- Chubu category {c!r}: {len(its)} files, e.g. {[i.get('path') for i in its[:2]]} ... {[i.get('path') for i in its[-2:]]}")
        ej = [i.get("path") for i in items if re.search(r"eria|jukyu", str(i.get("path")), re.I)]
        log(f"  eria/jukyu paths: {len(ej)}: {ej[:6]} ... {ej[-6:]}")
    attempt("Chubu index", a)
    for u in ("https://denkiyoho.hepco.co.jp/area/data/eria_jukyu_202611_01.csv", "https://denkiyoho.hepco.co.jp/area/data/csv/eria_jukyu_202611_01.csv",
              "https://denkiyoho.hepco.co.jp/area/data/20261203_hokkaido_jukyu.csv"):
        def b(u=u):
            st_, hd, fb, dt = get(u, timeout=40, headers={"Referer": "https://denkiyoho.hepco.co.jp/supply_demand_results.html"})
            log(f"- Hokkaido {u}: HTTP {st_}, {len(fb)} bytes: " + " | ".join(jp_text(fb).splitlines()[:3])[:250])
        attempt(u, b)
    def c():
        st_, hd, fb, dt = get("https://denkiyoho.hepco.co.jp/area/data/zip/202610-12_hokkaido_jukyu.zip", timeout=60)
        z = zipfile.ZipFile(io.BytesIO(fb))
        kinds = {}
        for n in z.namelist():
            kinds.setdefault(re.sub(r"\d{8}", "YYYYMMDD", n.rsplit("/", 1)[-1]), 0)
            kinds[re.sub(r"\d{8}", "YYYYMMDD", n.rsplit("/", 1)[-1])] += 1
        log(f"- Hokkaido 202610-12 zip: {len(z.namelist())} files, kinds {kinds}")
        fuel = [n for n in z.namelist() if "jukyu" in n.lower() or "nenryo" in n.lower()]
        if fuel:
            lines = jp_text(z.read(fuel[0])).splitlines()
            log(f"  {fuel[0]}: " + " | ".join(lines[:4])[:300])
    attempt("Hokkaido zip", c)


def jp_debug():
    """Why Kansai gave no days and Tohoku stops at October, with the real fetch code."""
    section("Japan debug: Kansai and Tohoku")
    import importlib.util, traceback
    spec = importlib.util.spec_from_file_location("gen", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fetch_apac_gen.py"))
    g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    for area, ym in (("JP-KNS", "202603"), ("JP-KNS", "202606"), ("JP-KNS", "202609")):
        code, name, url, ref = g.JP_AREAS[area]
        u = url.format(ym=ym)
        try:
            raw = g.get(u, headers={"Referer": ref}, timeout=60)
            lines = g.jp_text(raw).splitlines()
            log(f"- {area} {ym}: {len(raw)} bytes, {len(lines)} lines; " + " | ".join(l[:150] for l in lines[:4]))
            out = {}
            n = g.jp_parse(raw, out, date(2024, 4, 1), date(2026, 12, 31))
            log(f"  parsed {n} rows, {len(out)} days, slots: {[(k, out[k]['_n']) for k in sorted(out) if out[k]['_n'] != 48][:6]}")
            odd = [l for l in lines[2:] if not re.match(r"^\d{4}/\d{1,2}/\d{1,2},\d{1,2}:\d{2},", l)]
            log(f"  odd lines: {len(odd)}: {odd[:4]}")
        except Exception as e:  # noqa
            log(f"- {area} {ym}: {type(e).__name__}: {e}")
            log("  " + traceback.format_exc()[-600:].replace("\n", " | "))
    def a():
        st_, hd, body, dt = get("https://setsuden.nw.tohoku-epco.co.jp/download.html", timeout=40)
        t = jp_text(body)
        hits = sorted(set(re.findall(r'href="([^"]*(?:2026|realtime)[^"]*\.csv)"', t)))
        log(f"- Tohoku download page, 2026 and realtime files: {hits[-30:]}")
    attempt("Tohoku list", a)


def jp_kansai():
    section("Japan: Kansai 2026 files")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, locale="ja-JP")
        reqs = []
        pg.on("request", lambda r: reqs.append(r.url) if r.resource_type in ("xhr", "fetch") else None)
        pg.goto("https://www.kansai-td.co.jp/denkiyoho/area-performance/index.html", wait_until="domcontentloaded", timeout=40000)
        try:
            pg.wait_for_load_state("networkidle", timeout=10000)
        except Exception:  # noqa
            pass
        links = pg.eval_on_selector_all("a", "els => els.map(e => [e.href, (e.innerText || '').trim().slice(0, 20)])")
        for h, t in links:
            if re.search(r"eria_jukyu_2026|eria_jukyu_2025(0[1-3]|1)", h):
                log(f"    {t!r} -> {h}")
        log(f"  data requests: {reqs[:10]}")
        b.close()
    for ym in ("202603", "202606", "202609", "202610"):
        u = f"https://www.kansai-td.co.jp/interchange/denkiyoho/area-performance/eria_jukyu_{ym}_06.csv"
        def a(u=u):
            st_, hd, fb, dt = get(u, timeout=60, headers={"Referer": "https://www.kansai-td.co.jp/denkiyoho/area-performance/index.html"})
            lines = jp_text(fb).splitlines()
            log(f"- {u[-28:]}: HTTP {st_}, {len(lines)} lines: " + " | ".join(l[:140] for l in lines[:3]))
        attempt(ym, a)



# ---------------------------------------------------------------- Asian coal: Newcastle
def newc():
    """Newcastle coal: ICE's public chart data (as for JKM and API2) and the World Bank's monthly Australian coal price."""
    section("Newcastle coal: ICE product pages")
    from playwright.sync_api import sync_playwright
    pages = ["https://www.ice.com/products/1137/globalCOAL-Newcastle-Coal-Futures/data"]
    found = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for page in pages:
            caps = []
            pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
            pg.on("response", lambda r: caps.append((r.url, r.status)) if ("/api/" in r.url or r.request.resource_type in ("xhr", "fetch")) else None)
            try:
                resp = pg.goto(page, wait_until="networkidle", timeout=90000)
                pg.wait_for_timeout(5000)
                title = pg.title()
                log(f"- {page}: HTTP {resp.status if resp else '?'}, title {title!r}")
                if page.endswith("/Coal"):
                    hrefs = pg.eval_on_selector_all("a", "els => els.map(e => [e.textContent.trim(), e.href])")
                    hits = [h for h in hrefs if re.search(r"newcastle|globalcoal|richards|asia|coal", (h[0] + h[1]).lower()) and "/products/" in h[1]]
                    for t, h in hits[:25]:
                        log(f"    {t[:70]!r} {h}")
            except Exception as e:  # noqa
                log(f"- {page}: failed {type(e).__name__}: {str(e)[:150]}")
            cd = [u for u, st in caps if "contract-data" in u]
            m = re.search(r"productId=(\d+)&hubId=(\d+)", " ".join(cd))
            log(f"  contract-data: {cd[:2]}")
            if m:
                found[page] = (m.group(1), m.group(2))
            pg.close()
        b.close()
    base = "https://www.ice.com/marketdata/api/productguide/charting"
    for page, (pid, hub) in found.items():
        section(f"ICE product {pid}, hub {hub} ({page.split('/')[5] if len(page.split('/')) > 5 else page})")
        def a(pid=pid, hub=hub):
            st_, hd, body, dt = get(f"{base}/contract-data?productId={pid}&hubId={hub}&mode=2", timeout=30)
            rows = json.loads(body)
            log(f"- {len(rows)} contracts: " + ", ".join(f"{r.get('marketStrip')} (last {r.get('lastPrice')}, vol {r.get('volume')})" for r in rows[:40]))
            if rows:
                log("  keys: " + ", ".join(sorted(rows[0].keys())))
            for mode in (0, 1, 3):
                try:
                    st_, hd, b2, dt = get(f"{base}/contract-data?productId={pid}&hubId={hub}&mode={mode}", timeout=30)
                    r2 = json.loads(b2)
                    log(f"  mode {mode}: {len(r2)}: " + ", ".join(str(r.get('marketStrip')) for r in r2[:6]))
                except Exception as e:  # noqa
                    log(f"  mode {mode}: {type(e).__name__}")
            for r in rows[:3] + rows[11:12] + rows[23:24]:
                for span in (1, 2, 3):
                    try:
                        st_, hd, body, dt = get(f"{base}/data/historical?marketId={r['marketId']}&historicalSpan={span}", timeout=30)
                        bars = json.loads(body).get("bars") or []
                        log(f"  {r.get('marketStrip')} span {span}: {len(bars)} bars, first {bars[:1]}, last {bars[-1:]}")
                    except Exception as e:  # noqa
                        log(f"  {r.get('marketStrip')} span {span}: {type(e).__name__} {str(e)[:100]}")
        attempt(f"product {pid}", a)

    section("World Bank commodity prices (Pink Sheet), monthly")
    def wb():
        st_, hd, body, dt = get("https://www.worldbank.org/en/research/commodity-markets", timeout=60)
        hrefs = sorted(set(re.findall(r'href="([^"]+\.xlsx)"', body.decode("utf-8", "replace"))))
        log(f"- page HTTP {st_}; xlsx links: {hrefs[:6]}")
        mon = [h for h in hrefs if "Monthly" in h]
        if not mon:
            return
        st_, hd, x, dt = get(mon[0], timeout=120)
        log(f"- {mon[0]}: HTTP {st_}, {len(x)} bytes")
        import openpyxl
        wbk = openpyxl.load_workbook(io.BytesIO(x), read_only=True, data_only=True)
        log(f"- sheets: {wbk.sheetnames}")
        ws = wbk["Monthly Prices"]
        rows = list(ws.iter_rows(values_only=True))
        hdr_i = next(i for i, r in enumerate(rows) if r and any(isinstance(c, str) and "Coal" in c for c in r))
        hdr = rows[hdr_i]
        cols = [(j, c) for j, c in enumerate(hdr) if isinstance(c, str) and ("Coal" in c or "LNG" in c or "gas" in c.lower())]
        log(f"- columns: {cols}; units row: {[rows[hdr_i + 1][j] for j, _ in cols]}")
        data = [r for r in rows[hdr_i + 1:] if r and isinstance(r[0], str) and re.match(r"\d{4}M\d\d", r[0])]
        log(f"- months {data[0][0]} to {data[-1][0]}; last 8:")
        for r in data[-8:]:
            log("    " + r[0] + "  " + ", ".join(f"{c}={r[j]}" for j, c in cols))
    if "wb" in sys.argv[1:]:
        attempt("World Bank", wb)


# ---------------------------------------------------------------- long generation history
def longhist():
    """METI's monthly electricity statistics (電力調査統計 2-(1) 発電実績), NZ's oldest Generation_MD file, AEMO's MMSDM archive."""
    section("METI 電力調査統計: pages and files")
    base = "https://www.enecho.meti.go.jp/statistics/electric_power/ep002/"
    pages = {}
    def meti_pages():
        st_, hd, body, dt = get(base + "results.html", timeout=60)
        html = body.decode("utf-8", "replace")
        links = sorted(set(re.findall(r'href="([^"]+)"', html)))
        log(f"- results.html HTTP {st_}; {len(links)} links")
        for l in links:
            if re.search(r"xlsx?$|archive|results|\d{4}", l):
                log(f"    {l}")
        pages["html"] = html
    attempt("METI pages", meti_pages)
    def meti_file():
        html = pages.get("html", "")
        cand = re.findall(r'href="([^"]+\.xlsx?)"[^>]*>([^<]*)', html)
        hit = [h for h, t in cand if "2-1" in h or "2-(1)" in t or "発電実績" in t]
        log(f"- 2-(1) candidates: {hit[:6]}")
        url = hit[0] if hit else None
        if not url:
            return
        url = url if url.startswith("http") else base + url.lstrip("./") if not url.startswith("/") else "https://www.enecho.meti.go.jp" + url
        st_, hd, x, dt = get(url, timeout=120)
        log(f"- {url}: HTTP {st_}, {len(x)} bytes")
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(x), read_only=True, data_only=True)
        log(f"- sheets: {wb.sheetnames}")
        for sn in wb.sheetnames[:3]:
            ws = wb[sn]
            log(f"  sheet {sn}:")
            for i, r in enumerate(ws.iter_rows(values_only=True)):
                if i >= 45:
                    break
                cells = [str(c)[:14] for c in r[:16] if c is not None]
                if cells:
                    log("    " + str(i) + ": " + " | ".join(cells))
    attempt("METI 2-(1)", meti_file)
    def meti_machine():
        html = pages.get("html", "")
        for h in sorted(set(re.findall(r'href="([^"]+)"', html))):
            if "layout" in h.lower() or "kikai" in h.lower() or "csv" in h.lower() or "machine" in h.lower():
                log(f"    machine-readable? {h}")
    attempt("METI machine-readable", meti_machine)

    section("NZ Generation_MD: oldest files")
    NZB = "https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/Generation/Generation_MD/"
    for ym in ("199801", "200501", "201001", "201401", "201601", "201801"):
        def nz(ym=ym):
            req = urllib.request.Request(NZB + ym + "_Generation_MD.csv", method="HEAD", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                log(f"- {ym}: HTTP {r.status}, {r.headers.get('Content-Length')} bytes")
        attempt("NZ " + ym, nz)

    section("AEMO MMSDM archive")
    for ym in ("2023/MMSDM_2023_01", "2024/MMSDM_2024_01"):
        def mm(ym=ym):
            url = f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{ym}/MMSDM_Historical_Data_SQLLoader/DATA/"
            st_, hd, body, dt = get(url, timeout=120)
            html = body.decode("utf-8", "replace")
            rows = re.findall(r'(\d+)\s*<A HREF="([^"]+)"', html, re.I) or re.findall(r'<A HREF="([^"]+)"', html, re.I)
            log(f"- {url}: HTTP {st_}, {len(html)} chars")
            for m in re.finditer(r'(\S+\s+\S+\s+(?:AM|PM)?\s*)?(\d+)\s+<A HREF="([^"]+)">', html, re.I):
                name = m.group(3)
                if re.search(r"UNIT_SCADA|ROOFTOP_PV_ACTUAL|GENUNITS|DUALLOC|DUDETAILSUMMARY", name, re.I):
                    log(f"    {m.group(2)} bytes  {name.rsplit('/', 1)[-1]}")
        attempt("MMSDM " + ym, mm)


def longhist2():
    """METI archive pages, the Climate Change Commission's NZ ETS spreadsheet, MfE auction reports, old WA facility files."""
    section("METI archive")
    def arch():
        st_, hd, body, dt = get("https://www.enecho.meti.go.jp/statistics/electric_power/ep002/results_archive.html", timeout=60)
        html = body.decode("utf-8", "replace")
        links = sorted(set(re.findall(r'href="([^"]+)"', html)))
        log(f"- HTTP {st_}; {len(links)} links")
        for l in links:
            if re.search(r"2-1-|results_archive|archive", l):
                log(f"    {l}")
    attempt("METI archive", arch)
    def fy2016():
        import openpyxl
        for fy in (2016, 2023):
            url = f"https://www.enecho.meti.go.jp/statistics/electric_power/ep002/xls/{fy}/2-1-{fy}.xlsx"
            try:
                st_, hd, x, dt = get(url, timeout=120)
            except Exception as e:  # noqa
                log(f"- {url}: {type(e).__name__} {str(e)[:80]}")
                continue
            wb = openpyxl.load_workbook(io.BytesIO(x), read_only=True, data_only=True)
            log(f"- {url}: {len(x)} bytes, sheets {wb.sheetnames}")
            ws = wb[wb.sheetnames[1]]
            rows = list(ws.iter_rows(values_only=True))
            for i in (0, 1, 2):
                log(f"    row {i}: " + " | ".join(f"{j}:{str(c)[:10]}" for j, c in enumerate(rows[i]) if c is not None))
            for i, r in enumerate(rows):
                if r and isinstance(r[0], str) and ("合計" in r[0] or r[0].strip() in ("計", "総計")):
                    log(f"    total row {i}: " + " | ".join(str(c)[:10] for c in r[:40]))
            log(f"    rows: {len(rows)}; last: " + " | ".join(str(c)[:10] for c in rows[-1][:12]))
    attempt("METI FY2016/2023 files", fy2016)

    section("NZ carbon: Climate Change Commission spreadsheet")
    def ccc():
        st_, hd, body, dt = get("https://www.climatecommission.govt.nz/our-advice-on-the-nz-ets/nz-ets-2027-2031", timeout=60)
        html = body.decode("utf-8", "replace")
        xs = sorted(set(re.findall(r'href="([^"]+\.xlsx)"', html)))
        log(f"- xlsx links: {xs}")
        import openpyxl
        for u in xs[:2]:
            u = u if u.startswith("http") else "https://www.climatecommission.govt.nz" + u
            st_, hd, x, dt = get(u, timeout=120)
            wb = openpyxl.load_workbook(io.BytesIO(x), read_only=True, data_only=True)
            log(f"- {u}: sheets {wb.sheetnames}")
            for sn in wb.sheetnames:
                if re.search(r"price|auction|secondary|NZU|market", sn, re.I):
                    ws = wb[sn]
                    rows = [r for r in ws.iter_rows(values_only=True)]
                    log(f"  sheet {sn}: {len(rows)} rows")
                    for i, r in enumerate(rows[:14]):
                        log("    " + " | ".join(str(c)[:16] for c in r[:10] if c is not None))
                    for r in rows[-4:]:
                        log("    ... " + " | ".join(str(c)[:16] for c in r[:10] if c is not None))
    attempt("CCC", ccc)
    def mfe():
        st_, hd, body, dt = get("https://environment.govt.nz/what-government-is-doing/areas-of-work/climate-change/ets/nz-ets-market/where-to-buy-new-zealand-emissions-units/", timeout=60)
        html = body.decode("utf-8", "replace")
        for l in sorted(set(re.findall(r'href="([^"]+)"', html))):
            if re.search(r"auction", l, re.I):
                log(f"    {l}")
        st_, hd, body, dt = get("https://www.etsauctions.govt.nz/noticeboard/december-2026-auction-results", timeout=60)
        t = re.sub(r"<[^>]+>", " ", body.decode("utf-8", "replace"))
        t = re.sub(r"\s+", " ", t)
        i = t.find("clearing")
        log(f"- Dec 2026 results page: {t[max(0, i - 400):i + 600]}")
    attempt("MfE / auctions", mfe)

    section("WA: older facility files")
    for name in ("facility-scada/facility-scada-2023-01.csv", "facility-scada/facility-scada-2016-01.csv", "facility-scada-csv/FacilityScada-2023-09.csv"):
        def wa(name=name):
            req = urllib.request.Request("https://data.wa.aemo.com.au/public/public-data/datafiles/" + name, method="HEAD", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                log(f"- {name}: HTTP {r.status}, {r.headers.get('Content-Length')} bytes")
        attempt("WA " + name, wa)
    def wa_head():
        st_, hd, body, dt = get("https://data.wa.aemo.com.au/public/public-data/datafiles/facility-scada/facility-scada-2023-01.csv", timeout=120)
        lines = body.decode("utf-8", "replace").splitlines()
        log(f"- facility-scada-2023-01: {len(lines)} lines; " + " || ".join(lines[:3]))
    attempt("WA old file head", wa_head)


def fixmonthly():
    """Formats behind the monthly history: METI's older and newer 2-(1) files, NZ's old dates, WA's rooftop files, MMSDM names."""
    import openpyxl
    section("METI 2-(1) files")
    for fy, name in ((2016, "2-1-H28.xlsx"), (2019, "2-1-2019.xlsx"), (2022, "2-1-2022.xlsx")):
        def m(fy=fy, name=name):
            url = f"https://www.enecho.meti.go.jp/statistics/electric_power/ep002/xls/{fy}/{name}"
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.enecho.meti.go.jp/statistics/electric_power/ep002/results_archive.html"})
            with urllib.request.urlopen(req, timeout=120) as r:
                x = r.read()
                log(f"- {url}: HTTP {r.status}, {len(x)} bytes, {r.headers.get('Content-Type')}, {r.headers.get('Content-Encoding')}")
            wb = openpyxl.load_workbook(io.BytesIO(x), read_only=True, data_only=True)
            log(f"  sheets: {wb.sheetnames}")
            ws = wb[wb.sheetnames[1]]
            rows = list(ws.iter_rows(values_only=True))
            for i, r in enumerate(rows[:6]):
                log(f"  row {i}: " + " | ".join(f"{j}:{c!r}"[:40] for j, c in enumerate(r) if c is not None))
            for i, r in enumerate(rows):
                if r and r[0] and ("合計" in str(r[0]) or "ＪＥＲＡ" in str(r[0]) or "JERA" in str(r[0])):
                    log(f"  row {i}: " + " | ".join(f"{j}:{c!r}"[:40] for j, c in enumerate(r) if c is not None))
            time.sleep(10)
        attempt(f"METI FY{fy}", m)
    section("NZ Generation_MD 201601 head")
    def nz():
        st_, hd, body, dt = get("https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/Generation/Generation_MD/201601_Generation_MD.csv", timeout=120)
        lines = body.decode("utf-8", "replace").splitlines()
        for l in lines[:3]:
            log("    " + l[:300])
    attempt("NZ", nz)
    section("WA datafiles")
    def wa():
        for u in ("https://data.wa.aemo.com.au/public/public-data/datafiles/", "https://data.wa.aemo.com.au/public/public-data/datafiles/estimated-dpv-csv/",
                  "https://data.wa.aemo.com.au/public/public-data/datafiles/distributed-pv/"):
            try:
                st_, hd, body, dt = get(u, timeout=60)
                t = body.decode("utf-8", "replace")
                links = sorted(set(re.findall(r'href="([^"]+)"', t)))
                log(f"- {u}: HTTP {st_}; {len(links)} links: " + ", ".join(l.rsplit('/', 2)[-2] + "/" + l.rsplit('/', 1)[-1] if l.endswith('/') else l.rsplit('/', 1)[-1] for l in links[:60]))
            except Exception as e:  # noqa
                log(f"- {u}: {type(e).__name__} {str(e)[:80]}")
    attempt("WA", wa)
    section("MMSDM names")
    for ym in ("2016/MMSDM_2016_01", "2020/MMSDM_2020_06", "2025/MMSDM_2025_01"):
        def mm(ym=ym):
            url = f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{ym}/MMSDM_Historical_Data_SQLLoader/DATA/"
            st_, hd, body, dt = get(url, timeout=120)
            t = body.decode("utf-8", "replace")
            names = re.findall(r'href="([^"]+)"', t, re.I)
            hit = [n.rsplit("/", 1)[-1] for n in names if re.search(r"UNIT_SCADA|ROOFTOP|GENUNITS|DUALLOC|DUDETAILSUMMARY", n, re.I)]
            log(f"- {ym}: {len(names)} links; " + ", ".join(hit[:12]))
            if not hit:
                log("    first links: " + ", ".join(n.rsplit('/', 1)[-1] for n in names[:15]))
        attempt("MMSDM " + ym, mm)
    def mm_root():
        url = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2025/MMSDM_2025_01/"
        st_, hd, body, dt = get(url, timeout=120)
        log(f"- {url}: " + ", ".join(n.rsplit('/', 2)[-2] + '/' for n in re.findall(r'href="([^"]+/)"', body.decode('utf-8', 'replace'), re.I)[:15]))
    attempt("MMSDM 2025 root", mm_root)


def metidebug():
    """Run the monthly script's METI reader on two fiscal years and show what it sees."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fetch_apac_gen_monthly as M
    import openpyxl
    for fy in (2019, 2016):
        url = M.METI + M.meti_file(fy)
        raw = M.G.get(url, headers={"Referer": M.METI + "results.html"}, timeout=180)
        log(f"- FY{fy}: {len(raw)} bytes, starts {raw[:4]!r}")
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        sn = wb.sheetnames[1]
        ws = wb[sn]
        log(f"  {sn}: dims {ws.max_row} x {ws.max_column}, calc dims {getattr(ws, 'calculate_dimension', lambda: '?')()}")
        rows = list(ws.iter_rows(values_only=True))
        log(f"  rows {len(rows)}; lengths of rows 1-5: {[len(r) for r in rows[:6]]}; row 3 types: {[type(c).__name__ for c in rows[3][:28]]}")
        for i, r in enumerate(rows):
            if r and r[0] and str(r[0]).strip().replace(chr(12288), "") in ("合計", "計", "総計"):
                log(f"  total-like row {i}: {r[:28]}")
        log(f"  last rows: {[r[:3] for r in rows[-4:]]}")
        time.sleep(5)
    M.NOTES.clear()
    log(f"- fetch_jp 2019-04..2019-05: {M.fetch_jp('2019-04', '2019-05')}; notes {M.NOTES}")


def india():
    """India: IEX day-ahead prices (the page's own data calls), Grid-India's daily PSP report files."""
    from playwright.sync_api import sync_playwright
    section("IEX day-ahead market snapshot: data calls")
    for page in ("https://www.iexindia.com/market-data/day-ahead-market/market-snapshot", "https://www.iexindia.com/market-data/day-ahead-market/area-prices"):
        def f(page=page):
            caps = []
            with sync_playwright() as p:
                b = p.chromium.launch(channel="chrome", headless=True)
                pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
                pg.on("response", lambda r: caps.append((r.url, r.status, r.headers.get("content-type", ""))) if r.request.resource_type in ("xhr", "fetch") else None)
                resp = pg.goto(page, wait_until="networkidle", timeout=90000)
                pg.wait_for_timeout(6000)
                log(f"- {page}: HTTP {resp.status if resp else '?'}, title {pg.title()!r}")
                txt = pg.inner_text("body")[:1500].replace("\n", " | ")
                log(f"  text: {txt[:900]}")
                for u, st_, ct in caps[:30]:
                    log(f"  xhr {st_} {ct[:30]} {u[:200]}")
                for u, st_, ct in caps:
                    if "json" in ct and st_ == 200 and re.search(r"market|price|dam|snapshot", u, re.I):
                        try:
                            body = pg.request.get(u).text()
                            log(f"  sample {u[:120]}: {body[:600]}")
                        except Exception as e:  # noqa
                            log(f"  sample failed {type(e).__name__}")
                        break
                b.close()
        attempt("IEX " + page.rsplit("/", 1)[-1], f)
    section("Grid-India daily PSP report")
    from datetime import date as _d, timedelta as _td
    for back in (1, 2, 3):
        d = _d.today() - _td(days=back)
        fy = f"{d.year}-{d.year + 1}" if d.month >= 4 else f"{d.year - 1}-{d.year}"
        base = f"https://report.grid-india.in/ReportData/Daily%20Report/PSP%20Report/{fy}/{d:%B}%20{d.year}/{d:%d.%m.%y}_NLDC_PSP"
        for ext in (".pdf", ".xls", ".xlsx"):
            def g(u=base + ext):
                req = urllib.request.Request(u, method="GET", headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as r:
                    x = r.read()
                    log(f"- {u}: HTTP {r.status}, {len(x)} bytes, {r.headers.get('Content-Type')}")
                    if ext != ".pdf":
                        import openpyxl
                        try:
                            wb = openpyxl.load_workbook(io.BytesIO(x), read_only=True, data_only=True)
                            log(f"  sheets {wb.sheetnames}")
                        except Exception as e:  # noqa
                            log(f"  not xlsx: {type(e).__name__}")
            attempt(f"PSP {d} {ext}", g)
    def gi():
        st_, hd, body, dt = get("https://grid-india.in/en/reports/daily-psp-report", timeout=60)
        t = body.decode("utf-8", "replace")
        log(f"- grid-india.in daily PSP page: HTTP {st_}; links: " + ", ".join(sorted(set(re.findall(r'href="([^"]*(?:PSP|psp|xls)[^"]*)"', t)))[:10]))
    attempt("grid-india page", gi)


def indiatwo():
    """India generation: which official hosts answer from GitHub's runners at all."""
    for u in ("https://grid-india.in/", "https://www.grid-india.in/", "https://report.grid-india.in/", "https://posoco.in/",
              "https://cea.nic.in/daily-generation-report/?lang=en", "https://npp.gov.in/publishedReports", "https://vidyutpravah.in/",
              "https://www.iexindia.com/market-data/day-ahead-market/market-snapshot"):
        def f(u=u):
            st_, hd, body, dt = get(u, timeout=45)
            t = body.decode("utf-8", "replace")
            links = sorted(set(re.findall(r'href="([^"]*(?:psp|PSP|generation|Generation|dgr|DGR|xls|pdf)[^"]*)"', t)))
            log(f"- {u}: HTTP {st_}, {len(body)} bytes; links: {links[:8]}")
        attempt(u, f)


def iex():
    """IEX day-ahead snapshot: the delivery-period choices, the request behind Update Report, and Export."""
    from playwright.sync_api import sync_playwright
    page = "https://www.iexindia.com/market-data/day-ahead-market/market-snapshot"
    reqs = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000}, accept_downloads=True)
        pg = ctx.new_page()
        def onreq(r):
            if r.method == "POST" or "api" in r.url.lower():
                reqs.append(r)
        pg.on("request", onreq)
        pg.goto(page, wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(4000)
        log(f"- loaded; url {pg.url}")
        html = pg.content()
        for m in re.finditer(r'<(select|input|button)[^>]*>', html):
            t = m.group(0)
            if re.search(r"deliver|period|interval|update|export|date|select", t, re.I):
                log(f"  el: {t[:220]}")
        # the delivery period control
        for txt in ("Today", "Delivery Period"):
            try:
                el = pg.get_by_text(txt, exact=True).first
                el.click(timeout=5000)
                pg.wait_for_timeout(1500)
                opts = pg.locator("[role=option], li").all_inner_texts()
                log(f"  after clicking {txt!r}: options {[o.strip() for o in opts if o.strip()][:40]}")
                break
            except Exception as e:  # noqa
                log(f"  click {txt!r}: {type(e).__name__}")
        try:
            pg.get_by_text("Yesterday", exact=True).first.click(timeout=5000)
            pg.wait_for_timeout(800)
            pg.get_by_text("Update Report").first.click(timeout=5000)
            pg.wait_for_timeout(5000)
            rows = pg.locator("table tr").all_inner_texts()
            log(f"  yesterday: {len(rows)} rows; first {rows[1:3]}; last {rows[-2:]}")
        except Exception as e:  # noqa
            log(f"  yesterday: {type(e).__name__} {str(e)[:120]}")
        for r in reqs[:12]:
            try:
                resp = r.response()
                body = resp.text()[:500] if resp else ""
            except Exception:  # noqa
                body = "?"
            log(f"  {r.method} {r.url[:160]} hdr={ {k: v for k, v in r.headers.items() if k.lower() in ('next-action', 'content-type', 'next-router-state-tree')} } post={str(r.post_data)[:300]!r} -> {body[:400]!r}")
        try:
            with pg.expect_download(timeout=20000) as dl:
                pg.get_by_text("Export").first.click()
            d = dl.value
            path = d.path()
            log(f"  export: {d.suggested_filename}, {os.path.getsize(path)} bytes")
        except Exception as e:  # noqa
            log(f"  export: {type(e).__name__} {str(e)[:120]}")
        b.close()


def iextest():
    """fetch_apac.fetch_iex on the daily window and on a month of history."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fetch_apac as A
    from datetime import date as _d, timedelta as _td
    for a, z in ((_d.today() - _td(days=10), _d.today() + _td(days=1)), (_d(2022, 4, 1), _d(2022, 4, 20))):
        out, _ = A.fetch_iex(a, z)
        ks = sorted(out)
        log(f"- {a} to {z}: {len(ks)} days; first {ks[:1]} {[out[k]['IN'] for k in ks[:1]]}; last {ks[-1:]} {[out[k]['IN'] for k in ks[-1:]]}")
    log("- notes: " + " | ".join(A.SUMMARY[-10:]))


def iexdebug():
    """What the IEX page looks like at each step of fetch_iex."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fetch_apac as A
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_context(user_agent=A.UA, viewport={"width": 1400, "height": 1000}).new_page()
        pg.goto(A.IEX_PAGE, wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(3000)
        log(f"- selects: {pg.locator('.MuiSelect-select').count()}, texts {pg.locator('.MuiSelect-select').all_inner_texts()}")
        log(f"- tr: {pg.locator('table tr').count()}, tbody tr: {pg.locator('table tbody tr').count()}, td in row 1: {pg.locator('table tbody tr').first.locator('td').all_inner_texts() if pg.locator('table tbody tr').count() else '-'}")
        log(f"- th in row 1: {pg.locator('table tr').nth(1).locator('th, td').all_inner_texts() if pg.locator('table tr').count() > 1 else '-'}")
        pg.screenshot(path="diagnostics/apac/iex_1.png", full_page=False)
        try:
            pg.locator(".MuiSelect-select").nth(1).click()
            pg.wait_for_timeout(800)
            log(f"- options: {pg.get_by_role('option').all_inner_texts()}")
            pg.get_by_role("option", name="-Select Range-", exact=True).click()
            pg.wait_for_timeout(1500)
            pg.screenshot(path="diagnostics/apac/iex_2.png", full_page=False)
            ins = pg.locator("input:not([type=hidden])")
            log(f"- inputs after range: {[(ins.nth(i).get_attribute('placeholder'), ins.nth(i).get_attribute('value'), ins.nth(i).get_attribute('class')) for i in range(min(ins.count(), 10))]}")
        except Exception as e:  # noqa
            log(f"- range: {type(e).__name__} {str(e)[:200]}")
        try:
            pg.keyboard.press("Escape")
            A.iex_choose(pg, "Last 31 Days")
            log(f"- after Last 31 Days: tr {pg.locator('table tr').count()}; rows parsed { {k: len(v) for k, v in A.iex_rows(pg).items()} }")
            log(f"  pagination? {pg.locator('.MuiTablePagination-root, [class*=pagination]').all_inner_texts()[:3]}")
            pg.screenshot(path="diagnostics/apac/iex_3.png", full_page=False)
        except Exception as e:  # noqa
            log(f"- last31: {type(e).__name__} {str(e)[:200]}")
        b.close()


def gzpec():
    """Guangzhou Power Exchange (Southern region market): which public pages carry spot prices."""
    from playwright.sync_api import sync_playwright
    seen = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        caps = []
        pg.on("response", lambda r: caps.append((r.url, r.status, r.headers.get("content-type", ""))) if r.request.resource_type in ("xhr", "fetch") else None)
        for start in ("https://www.gzpec.cn/", "https://www.gzpec.cn/information/", "https://www.gzpec.cn/information/sjfb/", "https://www.gzpec.cn/information/scyx/"):
            try:
                resp = pg.goto(start, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(4000)
                links = pg.eval_on_selector_all("a", "els => els.map(e => [e.textContent.trim(), e.href])")
                log(f"- {start}: HTTP {resp.status if resp else '?'}; {len(links)} links")
                for t, h in links:
                    if h and h not in seen and re.search(r"现货|日前|实时|出清|价格|电价|数据|运行|信息发布|月报|周报|日报", t):
                        seen[h] = t
                        log(f"    {t[:60]!r} {h}")
            except Exception as e:  # noqa
                log(f"- {start}: {type(e).__name__} {str(e)[:100]}")
        for h, t in list(seen.items())[:25]:
            if "gzpec.cn" not in h:
                continue
            try:
                resp = pg.goto(h, wait_until="domcontentloaded", timeout=45000)
                pg.wait_for_timeout(2500)
                txt = pg.inner_text("body").replace("\n", " ")
                i = max(txt.find("现货"), 0)
                files = [x for x in pg.eval_on_selector_all("a", "els => els.map(e => e.href)") if re.search(r"\.(xlsx?|csv|pdf)$", x or "", re.I)]
                log(f"  > {t[:40]!r}: HTTP {resp.status if resp else '?'}; files {files[:5]}; text near 现货: {txt[i:i + 300]!r}")
            except Exception as e:  # noqa
                log(f"  > {t[:40]!r}: {type(e).__name__}")
        log("  xhr: " + " | ".join(f"{st_} {u[:120]}" for u, st_, ct in caps[:15]))
        b.close()


def dcc():
    """dianchacha.cn: what the public (logged-out) pages show for spot prices, and which API calls they make."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        caps = []
        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch"):
                try:
                    body = r.text()[:400]
                except Exception:  # noqa
                    body = ""
                caps.append((r.request.method, r.url, r.status, body))
        pg.on("response", on_resp)
        for url in ("https://www.dianchacha.cn/transaction",):
            caps.clear()
            try:
                resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(12000)
                txt = pg.inner_text("body")
                log(f"## {url}: HTTP {resp.status if resp else '?'}")
                i = txt.find("广东")
                log("text near 广东: " + repr(txt[max(i - 300, 0):i + 900]) if i >= 0 else "no 广东 in text; start: " + repr(txt[:900]))
                pg.screenshot(path="diagnostics/apac/dcc_tx.png", full_page=True)
                for m, u, st_, body in caps[:30]:
                    log(f"- {m} {st_} {u[:160]} :: {body[:300]!r}")
            except Exception as e:  # noqa
                log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
        # try clicking 广东 in the trading block
        try:
            caps.clear()
            pg.get_by_text("广东", exact=True).first.click(timeout=10000)
            pg.wait_for_timeout(4000)
            txt = pg.inner_text("body"); i = txt.find("广东")
            log("after clicking 广东: " + repr(txt[max(i - 200, 0):i + 1200]))
            pg.screenshot(path="diagnostics/apac/dcc_gd.png", full_page=True)
            for m, u, st_, body in caps[:30]:
                log(f"- {m} {st_} {u[:160]} :: {body[:300]!r}")
        except Exception as e:  # noqa
            log(f"click 广东: {type(e).__name__} {str(e)[:150]}")
        try:
            r = pg.request.get("https://www.dianchacha.cn/robots.txt", timeout=20000)
            log(f"robots.txt: HTTP {r.status} {r.text()[:400]!r}")
        except Exception as e:  # noqa
            log(f"robots.txt: {type(e).__name__}")
        b.close()


def mevr():
    """mevr.com.cn/gd: which requests feed the Guangdong dashboard, what they return, and its terms."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        caps = []
        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch", "document", "script"):
                try:
                    body = r.text()[:500] if r.request.resource_type in ("xhr", "fetch", "document") else ""
                except Exception:  # noqa
                    body = ""
                caps.append((r.request.resource_type, r.request.method, r.url, r.status, r.headers.get("content-type", ""), body))
        pg.on("response", on_resp)
        url = "https://mevr.com.cn/gd/#month=2026-12&date=2026-12-10&surface=dashboard&year=2026"
        try:
            resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(15000)
            log(f"## {url}: HTTP {resp.status if resp else '?'}")
            txt = pg.inner_text("body")
            log("text: " + repr(txt[:2500]))
            pg.screenshot(path="diagnostics/apac/mevr.png", full_page=True)
        except Exception as e:  # noqa
            log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
        for t, m, u, st_, ct, body in caps[:60]:
            log(f"- {t} {m} {st_} {ct[:30]} {u[:200]} :: {body[:400]!r}")
        for extra in ("https://mevr.com.cn/robots.txt", "https://mevr.com.cn/", "https://mevr.com.cn/gd/data/", "https://mevr.com.cn/about"):
            try:
                r = pg.request.get(extra, timeout=20000)
                log(f"{extra}: HTTP {r.status} {r.text()[:600]!r}")
            except Exception as e:  # noqa
                log(f"{extra}: {type(e).__name__}")
        b.close()


def mevrhtml():
    """Save mevr.com.cn/gd page source and find where its daily figures live."""
    import urllib.request
    req = urllib.request.Request("https://mevr.com.cn/gd/", headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    os.makedirs("diagnostics/apac/mevr", exist_ok=True)
    open("diagnostics/apac/mevr/gd.html", "w", encoding="utf-8").write(html)
    log(f"gd.html: {len(html)} chars")
    for m in re.finditer(r"<script([^>]*)>", html):
        log(f"- script{m.group(1)[:200]}")
    for kw in ("387.73", "2026-12-10", "dayAhead", "da_avg", "日前加权", "fetch(", ".json", "reports"):
        i = html.find(kw)
        log(f"{kw!r}: {html.count(kw)} hits; first: {html[max(i-200,0):i+300]!r}" if i >= 0 else f"{kw!r}: none")


def nengapp():
    """nengapp.com (能见资讯): does it repost Shanxi PX's daily market notes, and can the series be listed?"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        caps = []
        pg.on("response", lambda r: caps.append((r.request.method, r.url, r.status, r.headers.get("content-type", ""))) if r.request.resource_type in ("xhr", "fetch") else None)
        for url in ("https://www.nengapp.com/zixun/51c22003e2c1242f2e38b91fba7415c9",
                    "https://www.nengapp.com/search?keyword=%E5%B1%B1%E8%A5%BF%E7%94%B5%E5%8A%9B%E4%BA%A4%E6%98%93%E4%B8%AD%E5%BF%83%E6%AF%8F%E6%97%A5%E5%B8%82%E5%9C%BA%E4%BF%A1%E6%81%AF",
                    "https://www.nengapp.com/"):
            caps.clear()
            try:
                resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(6000)
                txt = pg.inner_text("body")
                log(f"## {url}: HTTP {resp.status if resp else '?'}")
                log("text: " + repr(txt[:1800]))
                links = pg.eval_on_selector_all("a", "els => els.map(e => [e.textContent.trim(), e.href])")
                for t, h in links:
                    if re.search(r"每日市场信息|山西电力交易中心|作者|专栏|电力交易", t or ""):
                        log(f"   link {t[:60]!r} {h}")
                for m, u, st_, ct in caps[:20]:
                    log(f"- {m} {st_} {ct[:30]} {u[:200]}")
            except Exception as e:  # noqa
                log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
        try:
            r = pg.request.get("https://www.nengapp.com/robots.txt", timeout=20000)
            log(f"robots: HTTP {r.status} {r.text()[:500]!r}")
        except Exception as e:  # noqa
            log(f"robots: {type(e).__name__}")
        b.close()


def nengapp2():
    """nengapp.com: list the Shanxi daily notes via the site's own search call, and how recent they are."""
    import urllib.parse, urllib.request
    for q in ("山西电力交易中心", "山西电力交易中心&page_number=1&page_size=20", "甘肃电力交易中心", "广东电力交易中心", "蒙西电力交易中心"):
        url = "https://www.nengapp.com/pc/v1/search_news_by_MM_code?content=" + urllib.parse.quote(q.split("&")[0]) + ("&" + q.split("&", 1)[1] if "&" in q else "")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.nengapp.com/"})
            body = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")
            try:
                js = json.loads(body)["data"]
                log(f"## {q}: total {js.get('total')}; " + " | ".join(f"{x['publish_time'][:10]} {x['title'][:40]} {x['id']}" for x in js.get("data", [])))
            except Exception:  # noqa
                log(f"## {q}: {body[:600]!r}")
        except Exception as e:  # noqa
            log(f"## {q}: {type(e).__name__} {str(e)[:120]}")
    for sm in ("https://www.nengapp.com/sitemap-6.xml", "https://www.nengapp.com/sitemap-1.xml"):
        try:
            req = urllib.request.Request(sm, headers={"User-Agent": UA})
            body = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")
            locs = re.findall(r"<loc>([^<]+)</loc>", body)
            log(f"{sm}: {len(locs)} urls; first {locs[:2]} last {locs[-2:]}; lastmod sample {re.findall(r'<lastmod>([^<]+)</lastmod>', body)[-2:]}")
        except Exception as e:  # noqa
            log(f"{sm}: {type(e).__name__}")


def mysteel():
    """dianli.mysteel.com: are the provincial spot tables public, and how are they served?"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        caps = []
        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch"):
                try:
                    body = r.text()[:500]
                except Exception:  # noqa
                    body = ""
                caps.append((r.request.method, r.url, r.status, r.headers.get("content-type", ""), body))
        pg.on("response", on_resp)
        seen = {}
        for url in ("https://dianli.mysteel.com/",):
            try:
                resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(8000)
                log(f"## {url}: HTTP {resp.status if resp else '?'}")
                log("text: " + repr(pg.inner_text("body")[:2500]))
                pg.screenshot(path="diagnostics/apac/mysteel_home.png", full_page=True)
                for t, h in pg.eval_on_selector_all("a", "els => els.map(e => [e.textContent.trim(), e.href])"):
                    if h and h not in seen and re.search(r"现货|日前|实时|出清|交易|价格|电价|山西|山东|广东|甘肃|蒙西", t or ""):
                        seen[h] = t
                for h, t in list(seen.items())[:40]:
                    log(f"   link {t[:50]!r} {h}")
            except Exception as e:  # noqa
                log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
        for m, u, st_, ct, body in caps[:40]:
            log(f"- {m} {st_} {ct[:30]} {u[:180]} :: {body[:300]!r}")
        spot = [h for h, t in seen.items() if re.search(r"现货", t or "")][:4]
        for h in spot:
            caps.clear()
            try:
                resp = pg.goto(h, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(8000)
                txt = pg.inner_text("body")
                log(f"## spot page {h}: HTTP {resp.status if resp else '?'}; text: {txt[:2500]!r}")
                pg.screenshot(path=f"diagnostics/apac/mysteel_spot{spot.index(h)}.png", full_page=True)
                for m, u, st_, ct, body in caps[:25]:
                    log(f"- {m} {st_} {ct[:30]} {u[:180]} :: {body[:400]!r}")
            except Exception as e:  # noqa
                log(f"## spot page {h}: {type(e).__name__} {str(e)[:150]}")
        try:
            r = pg.request.get("https://dianli.mysteel.com/robots.txt", timeout=20000)
            log(f"robots: HTTP {r.status} {r.text()[:500]!r}")
        except Exception as e:  # noqa
            log(f"robots: {type(e).__name__}")
        b.close()


def mysteel2():
    """Mysteel power: one daily Shanxi market page and the listing; is the table public?"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
        caps = []
        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch") and "dun.163" not in r.url and "stats.mysteel" not in r.url:
                try:
                    body = r.text()[:600]
                except Exception:  # noqa
                    body = ""
                caps.append((r.request.method, r.url, r.status, body))
        pg.on("response", on_resp)
        for i, url in enumerate(("https://dianli.mysteel.com/m/26121416/958593AC13503476.html",
                                 "https://dianli.mysteel.com/m/26121416/D750FD1ACD85253B.html",
                                 "https://dianli.mysteel.com/market/4d3i7l/")):
            caps.clear()
            try:
                resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(8000)
                txt = pg.inner_text("body")
                k = max(txt.find("当前位置"), 0)
                log(f"## {url}: HTTP {resp.status if resp else '?'}")
                log("text: " + repr(txt[k:k + 3500]))
                pg.screenshot(path=f"diagnostics/apac/mysteel_m{i}.png", full_page=True)
                tables = pg.eval_on_selector_all("table", "ts => ts.map(t => t.innerText.slice(0, 1500))")
                log(f"tables: {len(tables)}: " + " ||| ".join(repr(t) for t in tables[:3]))
                for m, u, st_, body in caps[:15]:
                    log(f"- {m} {st_} {u[:180]} :: {body[:500]!r}")
            except Exception as e:  # noqa
                log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
        b.close()


def energydc():
    """energydc.cn: how the provincial TOU tariff pages are served (static data or API), coverage, terms."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1100})
        caps = []
        def on_resp(r):
            if r.request.resource_type in ("xhr", "fetch", "document"):
                try:
                    body = r.text()[:900]
                except Exception:  # noqa
                    body = ""
                caps.append((r.request.resource_type, r.request.method, r.url, r.status, r.headers.get("content-type", ""), body))
        pg.on("response", on_resp)
        url = "https://energydc.cn/query/shanxi?d=2026-12-01&u=industrial-commercial-power&c=two-part-tariff&v=voltage-1-to-10kv-20kv"
        try:
            resp = pg.goto(url, wait_until="networkidle", timeout=90000)
            pg.wait_for_timeout(5000)
            log(f"## {url}: HTTP {resp.status if resp else '?'}")
            log("text: " + repr(pg.inner_text("body")[:5000]))
            pg.screenshot(path="diagnostics/apac/energydc.png", full_page=True)
            links = pg.eval_on_selector_all("a", "els => els.map(e => [e.textContent.trim(), e.href])")
            log("links: " + " | ".join(f"{t[:20]}={h}" for t, h in links[:80]))
        except Exception as e:  # noqa
            log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
        for t, m, u, st_, ct, body in caps[:40]:
            log(f"- {t} {m} {st_} {ct[:35]} {u[:200]} :: {body[:700]!r}")
        for extra in ("https://energydc.cn/robots.txt", "https://energydc.cn/sitemap.xml", "https://energydc.cn/about", "https://energydc.cn/terms"):
            try:
                r = pg.request.get(extra, timeout=20000)
                log(f"{extra}: HTTP {r.status} {r.text()[:1200]!r}")
            except Exception as e:  # noqa
                log(f"{extra}: {type(e).__name__}")
        b.close()


def tou2():
    """energydc terms text; MEVR national agent-purchase-price tool: data shape and TOU coverage."""
    from playwright.sync_api import sync_playwright
    import urllib.request
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1100})
        try:
            pg.goto("https://energydc.cn/terms", wait_until="networkidle", timeout=60000); pg.wait_for_timeout(3000)
            t = pg.inner_text("body"); i = max(t.find("服务协议"), 0)
            log("## energydc terms: " + repr(t[i:i + 6000]))
        except Exception as e:  # noqa
            log(f"terms: {type(e).__name__}")
        b.close()
    req = urllib.request.Request("https://mevr.com.cn/tools/grid-agent-price/", headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    os.makedirs("diagnostics/apac/mevr", exist_ok=True)
    open("diagnostics/apac/mevr/agent.html", "w", encoding="utf-8").write(html)
    log(f"## MEVR agent price page: {len(html)} chars")
    for m in re.finditer(r"(const|let|var)\s+([A-Za-z_0-9]+)\s*=\s*[\[{]", html):
        log(f"- var {m.group(2)} at {m.start()}")
    for kw in ("尖峰", "深谷", "分时", "时段", "两部制", "1-10", "voltage", ".json", "fetch("):
        i = html.find(kw)
        log(f"{kw!r}: {html.count(kw)} hits; first: {html[max(i-150,0):i+250]!r}" if i >= 0 else f"{kw!r}: none")


def edcmap():
    """energydc: region slugs from the query sitemap, and the URL each selector option leads to on a region page."""
    import urllib.request
    from playwright.sync_api import sync_playwright
    req = urllib.request.Request("https://energydc.cn/sitemap/sitemap_query_regions.xml", headers={"User-Agent": UA})
    sm = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    log(f"## sitemap_query_regions: {len(locs)}: " + " ".join(locs))
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1100})
        bodies = []
        def on_resp(r):
            if r.url.endswith("/eprice/price-list"):
                try:
                    bodies.append((r.request.post_data, r.text()[:1500]))
                except Exception:  # noqa
                    pass
        pg.on("response", on_resp)
        pg.goto("https://energydc.cn/query/shanxi", wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(3000)
        log(f"## plain shanxi page url after load: {pg.url}")
        for body, txt in bodies:
            log(f"   price-list body={body!r} -> {txt[:600]!r}")
        # selector option texts, clicked one by one; record resulting URL
        for label in ("单一制", "两部制", "不满1千伏", "1-10(20)千伏", "35千伏", "110千伏", "220千伏及以上", "工商业用电"):
            bodies.clear()
            try:
                el = pg.get_by_text(label, exact=True).last
                el.click(timeout=8000)
                pg.wait_for_timeout(2500)
                log(f"## click {label}: url {pg.url}")
                for body, txt in bodies:
                    log(f"   price-list body={body!r} -> {txt[:400]!r}")
            except Exception as e:  # noqa
                log(f"## click {label}: {type(e).__name__} {str(e)[:120]}")
        b.close()


def edcusage():
    """energydc: the customer-category options on Zhejiang's page and what Guangdong PRD-5's page shows."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1100}, timezone_id="Asia/Shanghai", locale="zh-CN")
        pg = ctx.new_page()
        calls = []
        pg.on("request", lambda r: calls.append((r.url.rsplit("/", 2)[-1], r.post_data)) if "/edc/api/v1/" in r.url else None)
        pg.goto("https://energydc.cn/query/zhejiang", wait_until="networkidle", timeout=90000); pg.wait_for_timeout(2000)
        t = pg.inner_text("body"); i = t.find("用电分类")
        log("## zhejiang selector text: " + repr(t[i:i + 400]))
        opts = pg.evaluate("""() => { const out = []; document.querySelectorAll('*').forEach(e => { if (e.children.length === 0 && /用电/.test(e.innerText || '') && (e.innerText || '').length < 20) out.push(e.innerText.trim()); }); return [...new Set(out)]; }""")
        log("## zhejiang usage-like labels: " + repr(opts))
        for lab in opts:
            if lab in ("用电分类", "工商业用电"):
                continue
            try:
                pg.get_by_text(lab, exact=True).last.click(timeout=6000); pg.wait_for_timeout(2500)
                log(f"## click {lab}: {pg.url}")
            except Exception as e:  # noqa
                log(f"## click {lab}: {type(e).__name__}")
        calls.clear()
        pg.goto("https://energydc.cn/query/guangdong-prd-5-cities", wait_until="networkidle", timeout=90000); pg.wait_for_timeout(3000)
        t = pg.inner_text("body"); i = t.find("分时电价查询与明细")
        log("## gd prd5 text: " + repr(t[i:i + 2500]))
        log("## gd prd5 calls: " + repr(calls[:20]))
        b.close()


def edcmore():
    """energydc: URL names for the extra voltage/category options; Jiangsu's two same-day records."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1100}, timezone_id="Asia/Shanghai", locale="zh-CN")
        pg = ctx.new_page()
        pl = []
        def on_resp(r):
            if r.url.endswith("/eprice/price-list"):
                try:
                    pl.append((r.request.post_data, r.text()))
                except Exception:  # noqa
                    pass
        pg.on("response", on_resp)
        for slug in ("beijing", "fujian", "hainan"):
            pg.goto(f"https://energydc.cn/query/{slug}", wait_until="networkidle", timeout=90000); pg.wait_for_timeout(2000)
            t = pg.inner_text("body"); i = t.find("用电分类"); j = t.find("用电分类、计价方式")
            log(f"## {slug} selectors: {t[i:j]!r}")
            labels = [x.strip() for x in t[i:j].split("\n") if x.strip() and x.strip() not in ("用电分类", "计价方式", "电压等级")]
            for lab in dict.fromkeys(labels):
                try:
                    pg.get_by_text(lab, exact=True).last.click(timeout=5000); pg.wait_for_timeout(1800)
                    log(f"   click {lab}: {pg.url.split('?', 1)[-1]} | last call {pl[-1][0] if pl else None}")
                except Exception as e:  # noqa
                    log(f"   click {lab}: {type(e).__name__}")
        pl.clear()
        pg.goto("https://energydc.cn/query/jiangsu?d=2026-12-15&u=industrial-commercial-power&c=single-part-tariff&v=voltage-under-1kv", wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(2000)
        for body, txt in pl:
            log(f"## jiangsu {body}: {txt[:3000]!r}")
        t = pg.inner_text("body"); i = t.find("分时电价明细表")
        log("## jiangsu table text: " + repr(t[i:i + 1500]))
        b.close()


def krsmp():
    """South Korea SMP: which public KPX / data.go.kr sources GitHub's runners can reach, and what they return."""
    import urllib.request
    def get(url, data=None, hdr=None):
        req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": UA}, **(hdr or {})))
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    for url in ("https://new.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc",
                "https://www.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc",
                "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202",
                "https://openapi.kpx.or.kr/",
                "https://www.data.go.kr/data/15150708/fileData.do",
                "https://www.data.go.kr/data/15086088/fileData.do",
                "https://apis.data.go.kr/B552115/SmpWithForecastDemand/getSmpWithForecastDemand?pageNo=1&numOfRows=24&dataType=json&date=20261215"):
        try:
            st_, ct, body = get(url)
            txt = body.decode("utf-8", "replace")
            i = max(txt.find("SMP"), 0)
            log(f"## {url}: HTTP {st_} {ct[:40]} {len(body)} bytes; near SMP: {re.sub(r'\\s+', ' ', txt[i:i + 700])!r}")
            for m in re.finditer(r'(href|onclick)=["\']([^"\']*(?:download|Download|excel|Excel|fileDown|csv|\.xls)[^"\']*)', txt):
                log(f"   link {m.group(2)[:200]}")
        except Exception as e:  # noqa
            log(f"## {url}: {type(e).__name__} {str(e)[:150]}")


def krsmp2():
    """KPX SMP Excel downloads (today / year, mainland and Jeju): what they hold; EPSIS export calls."""
    import urllib.request, io, zipfile
    def get(url, data=None, hdr=None):
        req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": UA, "Referer": "https://new.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc"}, **(hdr or {})))
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    os.makedirs("diagnostics/apac/kr", exist_ok=True)
    for act in ("smpInLand", "smpJeju"):
        for g in ("today", "year"):
            url = f"https://new.kpx.or.kr/xlsxdownload.es?act={act}&division={act}&gubun={g}"
            try:
                st_, ct, body = get(url)
                fn = f"diagnostics/apac/kr/{act}_{g}.xlsx"
                open(fn, "wb").write(body)
                rows = []
                try:
                    import openpyxl
                    wb = openpyxl.load_workbook(io.BytesIO(body), read_only=True, data_only=True)
                    for ws in wb.worksheets[:2]:
                        rr = list(ws.iter_rows(values_only=True))
                        rows.append((ws.title, len(rr), rr[:4], rr[-2:]))
                except Exception as e:  # noqa
                    rows = [f"not xlsx: {type(e).__name__}: {body[:200]!r}"]
                log(f"## {url}: HTTP {st_} {ct[:50]} {len(body)} bytes; {rows!r}"[:2500])
            except Exception as e:  # noqa
                log(f"## {url}: {type(e).__name__} {str(e)[:150]}")
    st_, ct, body = get("https://new.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc")
    t = body.decode("utf-8", "replace")
    i = t.find("<table"); log("## KPX page table: " + repr(re.sub(r"\\s+", " ", re.sub(r"<[^>]+>", " ", t[i:i + 6000]))[:1500]))
    for m in re.finditer(r"<(select|input)[^>]*(name|id)=[\"']([^\"']+)", t):
        log(f"   form field {m.group(3)}")
    st_, ct, body = get("https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202")
    t = body.decode("utf-8", "replace")
    for fn in ("function excelExport", "function csvExport", "function selectData", "function search", "ajax", "url :", "url:"):
        for m in list(re.finditer(re.escape(fn), t))[:3]:
            log(f"## epsis {fn}: {t[m.start():m.start() + 400]!r}")


def krhist():
    """EPSIS hourly SMP: how a year's data is loaded (the page's own form), mainland and Jeju; KPX Jeju page."""
    import urllib.request, urllib.parse, http.cookiejar
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    def get(url, data=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202"})
        with op.open(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    st_, t = get("https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202")
    for m in re.finditer(r"<form[^>]*>", t):
        log(f"form: {m.group(0)[:300]}")
    for m in re.finditer(r"<select[^>]*(?:name|id)=[\"']([^\"']+)[\"'][^>]*>(.*?)</select>", t, re.S):
        log(f"select {m.group(1)}: {re.findall(r'value=[\"\']([^\"\']*)', m.group(2))[:12]}")
    for kw in ("gridData", "chartData", "dataList", "var data", "selectEkmaSmpShd", ".ajax", "submit()", "rMateGrid", "setData"):
        for m in list(re.finditer(re.escape(kw), t))[:2]:
            log(f"## {kw}: {t[max(m.start() - 100, 0):m.start() + 500]!r}")
    st_, t = get("https://new.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc")
    for m in re.finditer(r'href="([^"]*smp[^"]*)"', t):
        log(f"KPX smp link: {m.group(1)}")


def krhist2():
    """EPSIS: the search form's parameters, then the page's own table call for a few days, mainland and Jeju."""
    import urllib.request, urllib.parse, http.cookiejar
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    ref = "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202"
    def get(url, data=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref, "X-Requested-With": "XMLHttpRequest"})
        with op.open(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    st_, t = get(ref)
    for m in re.finditer(r"<input[^>]*name=[\"']selKind[\"'][^>]*>[^<]*(?:<label[^>]*>[^<]*)?", t):
        log(f"selKind: {m.group(0)[:200]!r}")
    i = t.find("var beginDate"); log("## beginDate code: " + repr(t[i - 200:i + 1500]))
    i = t.find("selectEkmaSmpShd.ajax"); j = t.find("success", i); log("## success handler: " + repr(t[j:j + 1500]))
    for kind in ("", "1", "2", "land", "jeju", "001", "002"):
        for bd, ed in (("20261201", "20261203"), ("2026-12-01", "2026-12-03")):
            data = urllib.parse.urlencode({"beginDate": bd, "endDate": ed, "selYear": "2026", "selMonth": "12", "selKind": kind, "locale": ""}).encode()
            try:
                st_, r = get("https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShd.ajax", data)
                log(f"## kind={kind!r} {bd}-{ed}: HTTP {st_} {len(r)} chars: {r[:500]!r}")
            except Exception as e:  # noqa
                log(f"## kind={kind!r} {bd}: {type(e).__name__} {str(e)[:100]}")


def krhist3():
    """EPSIS: full table responses for mainland vs Jeju, and a whole year in one call."""
    import urllib.request, urllib.parse, http.cookiejar
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    ref = "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202"
    def get(url, data=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref, "X-Requested-With": "XMLHttpRequest"})
        with op.open(req, timeout=120) as r:
            return r.read().decode("utf-8", "replace")
    get(ref)
    os.makedirs("diagnostics/apac/kr", exist_ok=True)
    for kind in ("land", "jeju"):
        r = get("https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShd.ajax", urllib.parse.urlencode({"beginDate": "20261201", "endDate": "20261202", "selYear": "", "selMonth": "", "selKind": kind, "locale": ""}).encode())
        open(f"diagnostics/apac/kr/epsis_{kind}.txt", "w").write(r)
        log(f"## {kind}: {len(r)} chars")
    t0 = __import__("time").time()
    r = get("https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShd.ajax", urllib.parse.urlencode({"beginDate": "20220101", "endDate": "20221231", "selYear": "", "selMonth": "", "selKind": "land", "locale": ""}).encode())
    open("diagnostics/apac/kr/epsis_2022.txt", "w").write(r)
    log(f"## 2022 land: {len(r)} chars in {__import__('time').time() - t0:.0f}s")


def krhist4():
    """EPSIS Jeju for 2022 and Dec 2026; KPX Jeju daily page candidates."""
    import urllib.request, urllib.parse, http.cookiejar
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    ref = "https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShdChart.do?menuId=040202"
    def get(url, data=None, r_=ref):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": r_, "X-Requested-With": "XMLHttpRequest"})
        with op.open(req, timeout=120) as r:
            return r.read().decode("utf-8", "replace")
    os.makedirs("diagnostics/apac/kr", exist_ok=True)
    t = get(ref)
    i = t.find('id="selKind2"'); log("## around jeju radio: " + repr(t[i - 600:i + 300]))
    for kind, bd, ed, name in (("jeju", "20220101", "20221231", "jeju_2022"), ("jeju", "20261201", "20261215", "jeju_dec"), ("land", "20261201", "20261215", "land_dec")):
        get(ref)
        r = get("https://epsis.kpx.or.kr/epsisnew/selectEkmaSmpShd.ajax", urllib.parse.urlencode({"beginDate": bd, "endDate": ed, "selYear": "", "selMonth": "", "selKind": kind, "locale": ""}).encode())
        open(f"diagnostics/apac/kr/epsis_{name}.txt", "w").write(r); log(f"## {name}: {len(r)} chars")
    for u in ("https://new.kpx.or.kr/smpJeju.es?mid=a10606080200&device=pc", "https://new.kpx.or.kr/smpJeju.es?mid=a10606080300&device=pc", "https://new.kpx.or.kr/smpInland.es?mid=a10606080100&device=pc"):
        try:
            h = get(u, r_="https://new.kpx.or.kr/")
            open("diagnostics/apac/kr/kpx_" + re.sub(r"\W", "_", u[23:60]) + ".html", "w").write(h)
            log(f"## {u}: {len(h)} chars; title {re.findall(r'<title>([^<]*)', h)[:1]}; jeju links {sorted(set(re.findall(r'smp[A-Za-z]*\\.es\\?mid=[a-z0-9]+', h)))}")
        except Exception as e:  # noqa
            log(f"## {u}: {type(e).__name__} {str(e)[:100]}")


def smpmyph():
    """Malaysia Single Buyer SMP page and Philippines IEMOP market-data pages: what the browser fetches."""
    from playwright.sync_api import sync_playwright
    os.makedirs("diagnostics/apac/myph", exist_ok=True)
    pages = [("my_smp", "https://singlebuyer.com.my/market/market-data/system-marginal-price"),
             ("my_old", "https://www.singlebuyer.com.my/resourcesmarginal.php"),
             ("ph_lwap", "https://www.iemop.ph/market-data/load-weighted-average-prices-final/"),
             ("ph_gwap", "https://www.iemop.ph/market-data/generator-weighted-average-price-final/"),
             ("ph_rtd", "https://www.iemop.ph/market-data/rtd-lmp/"),
             ("ph_cat", "https://www.iemop.ph/market_data_category/rtd/")]
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for name, url in pages:
            section(f"{name}: {url}")
            caps = []
            pg = b.new_page(user_agent=UA, viewport={"width": 1400, "height": 1000})
            def on_resp(r, caps=caps):
                if r.request.resource_type in ("xhr", "fetch", "document"):
                    try:
                        body = r.body()[:600]
                    except Exception:  # noqa
                        body = b""
                    caps.append((r.request.method, r.url, r.status, r.headers.get("content-type", ""), r.request.post_data, body))
            pg.on("response", on_resp)
            try:
                resp = pg.goto(url, wait_until="networkidle", timeout=90000)
                log(f"- HTTP {resp.status if resp else '?'}")
            except Exception as e:  # noqa
                log(f"- failed: {type(e).__name__} {str(e)[:150]}")
            pg.wait_for_timeout(5000)
            try:
                html_ = pg.content()
                open(f"diagnostics/apac/myph/{name}.html", "w").write(html_)
                txt = pg.inner_text("body")
                log("- text: " + repr(re.sub(r"\s+", " ", txt)[:1500]))
                links = pg.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
                files = [l for l in links if re.search(r"\.(csv|zip|xlsx?|pdf)(\?|$)|download|post=", l, re.I)]
                log(f"- file-like links ({len(files)}): {files[:25]}")
            except Exception as e:  # noqa
                log(f"- read failed: {e}")
            for m, u, st_, ct, pd, body in caps[:40]:
                log(f"  {m} {st_} {u[:200]} [{ct[:40]}] post={str(pd)[:200]!r} body={body[:300]!r}")
            pg.close()
        b.close()


def smpmyphtwo():
    """Malaysia SMP API depth and forecast; IEMOP download script, file contents, archive depth, RTD price posts."""
    import base64
    os.makedirs("diagnostics/apac/myph", exist_ok=True)
    def g(url, data=None, ref=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url, "X-Requested-With": "XMLHttpRequest"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    section("Malaysia SMP API")
    for a, z in (("2010-01-01", "2012-12-31"), ("2015-01-01", "2015-01-03"), ("2019-01-01", "2019-01-02"), ("2022-01-01", "2022-01-02"), ("2026-12-14", "2027-01-31")):
        try:
            st_, ct, b = g(f"https://singlebuyer.com.my/api/v1/smp/actual-forecast?startDate={a}&endDate={z}", ref="https://singlebuyer.com.my/market/market-data/system-marginal-price")
            j = json.loads(b); d = (j.get("data") or j.get("meta", {}).get("data") or {})
            log(f"- {a}..{z}: HTTP {st_} {len(b)} B; keys {list(j)} meta {str(j.get('meta'))[:300]}")
            for k, v in (d.items() if isinstance(d, dict) else []):
                log(f"    {k}: {len(v)} points, first {v[:2]}, last {v[-2:]}")
        except Exception as e:  # noqa
            log(f"- {a}: {type(e).__name__} {str(e)[:150]}")
    section("IEMOP")
    st_, ct, b = g("https://www.iemop.ph/wp-content/plugins/iemop-market-downloads/public/js/market-downloads-public.js?ver=5.5.3")
    t = b.decode("utf-8", "replace"); open("diagnostics/apac/myph/iemop_md.js", "w").write(t)
    log(f"- js {len(t)} chars; download bits: {[t[max(0, m.start() - 200):m.start() + 300] for m in re.finditer('download', t)][:4]}")
    ajax = "https://www.iemop.ph/wp-admin/admin-ajax.php"
    for pid, df in ((276300, ""), (276300, "01/01/2022 - 01/31/2022"), (276300, "01/01/2024 - 01/10/2024"), (276300, "11/01/2026 - 12/16/2026")):
        try:
            st_, ct, b = g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_data_files", "sort": "asc", "datefilter": df, "page": 1, "post_id": pid}).encode(), ref="https://www.iemop.ph/market-data/load-weighted-average-prices-final/")
            j = json.loads(b)
            src = [base64.b64decode(x).decode() for x in j.get("source", [])]
            log(f"- post {pid} filter {df!r}: count {j.get('count')} keys {list(j)} first {src[:2]} last {src[-1:]}")
        except Exception as e:  # noqa
            log(f"- post {pid} {df!r}: {type(e).__name__} {str(e)[:150]}")
    for u in ("https://www.iemop.ph/wp-content/uploads/downloads/data/finallwap/final_lwap_20261125.csv",
              "https://www.iemop.ph/wp-content/uploads/downloads/data/finallwap/final_lwap_20220115.csv"):
        try:
            st_, ct, b = g(u, ref="https://www.iemop.ph/market-data/load-weighted-average-prices-final/")
            open("diagnostics/apac/myph/" + u.rsplit("/", 1)[1], "wb").write(b[:200000])
            log(f"- {u}: HTTP {st_} {ct} {len(b)} B; head {b[:700]!r}")
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:150]}")
    # RTD category: find posts for market clearing price / prices and schedules
    st_, ct, b = g("https://www.iemop.ph/market_data_category/rtd/")
    t = b.decode("utf-8", "replace")
    links = sorted(set(re.findall(r'href="(https://www\.iemop\.ph/market-data/[^"]+)"', t)))
    log(f"- RTD posts: {links}")
    for u in links:
        if any(k in u for k in ("market-clearing-price", "prices-and-schedules", "lmp")) and "reserve" not in u:
            try:
                st_, ct, h = g(u)
                h = h.decode("utf-8", "replace")
                pid = re.findall(r"post_id[\"' :=]+(\d+)|postid[^0-9]{0,10}(\d+)|\?post=(\d+)", h)
                pid = next((x for t3 in pid for x in t3 if x), None)
                log(f"  {u}: post {pid}")
                if pid:
                    st_, ct, b2 = g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_data_files", "sort": "", "datefilter": "", "page": 1, "post_id": pid}).encode(), ref=u)
                    j = json.loads(b2); src = [base64.b64decode(x).decode() for x in j.get("source", [])]
                    log(f"    count {j.get('count')} files {src[:2]}")
                    if src:
                        fu = "https://www.iemop.ph/" + src[0].split("/var/www/html/", 1)[1]
                        st_, ct, b3 = g(fu, ref=u)
                        open("diagnostics/apac/myph/" + fu.rsplit("/", 1)[1], "wb").write(b3[:300000])
                        log(f"    {fu}: {ct} {len(b3)} B head {b3[:600]!r}")
            except Exception as e:  # noqa
                log(f"  {u}: {type(e).__name__} {str(e)[:150]}")


def phmore():
    """IEMOP: original LWAP lag and format; Daily/Monthly Pricing Conditions Report archive depth."""
    import base64
    os.makedirs("diagnostics/apac/myph", exist_ok=True)
    def g(url, data=None, ref=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url, "X-Requested-With": "XMLHttpRequest"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    ajax = "https://www.iemop.ph/wp-admin/admin-ajax.php"
    def files(page, pid=None, pages=1):
        st_, ct, h = g(page)
        h = h.decode("utf-8", "replace")
        if pid is None:
            m = re.search(r"post=(\d+)", h) or re.search(r'post_id["\']?\s*[:=]\s*["\']?(\d+)', h)
            pid = m.group(1) if m else None
        out = []
        for pg in range(1, pages + 1):
            st_, ct, b = g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_data_files", "sort": "", "datefilter": "", "page": pg, "post_id": pid}).encode(), ref=page)
            j = json.loads(b)
            out += [base64.b64decode(x).decode() for x in j.get("source", [])]
            cnt = j.get("count")
        return pid, cnt, out, h
    section("LWAP original")
    pid, cnt, src, _ = files("https://www.iemop.ph/market-data/load-weighted-average-prices-original/")
    log(f"- post {pid} count {cnt} newest {src[:3]} oldest-on-page {src[-1:]}")
    if src:
        fu = "https://www.iemop.ph/" + src[0].split("/var/www/html/", 1)[1]
        st_, ct, b = g(fu); open("diagnostics/apac/myph/" + fu.rsplit("/", 1)[1], "wb").write(b[:300000])
        log(f"- {fu}: {len(b)} B head {b[:500]!r}")
    section("Report pages")
    st_, ct, h = g("https://www.iemop.ph/the-market/market-reports/")
    h = h.decode("utf-8", "replace")
    links = sorted(set(re.findall(r'href="(https://www\.iemop\.ph/[^"]*(?:pricing|summary|highlights)[^"]*)"', h, re.I)))
    log(f"- links: {links}")
    for u in links:
        if "pricing" not in u.lower():
            continue
        try:
            pid, cnt, src, hh = files(u)
            log(f"- {u}: post {pid} count {cnt} newest {src[:2]} oldest-on-page {src[-1:]}")
            txt = re.sub(r"<[^>]+>", " ", hh); txt = re.sub(r"\s+", " ", txt)
            i = txt.lower().find("pricing"); log("   text: " + txt[i:i + 600])
            if src and cnt:
                # last page = oldest
                last = (int(cnt) + 24) // 25
                st_, ct, b = g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_data_files", "sort": "", "datefilter": "", "page": last, "post_id": pid}).encode(), ref=u)
                old = [base64.b64decode(x).decode() for x in json.loads(b).get("source", [])]
                log(f"   page {last} (oldest): {old[-3:]}")
                fu = "https://www.iemop.ph/" + src[0].split("/var/www/html/", 1)[1]
                st_, ct, b = g(fu); open("diagnostics/apac/myph/rep_" + fu.rsplit("/", 1)[1], "wb").write(b)
                log(f"   newest file {fu}: {ct} {len(b)} B")
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:150]}")


def phrep():
    """IEMOP pricing-conditions report pages in a browser: the files they list, oldest and newest."""
    from playwright.sync_api import sync_playwright
    import base64
    pages = ["https://www.iemop.ph/market-reports/daily-pricing-conditions-report/",
             "https://www.iemop.ph/market-reports/monthly-pricing-conditions-report/",
             "https://www.iemop.ph/market-reports/2023-market-operations-highlights/"]
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for url in pages:
            section(url)
            caps = []
            pg = b.new_page(user_agent=UA)
            pg.on("response", lambda r, caps=caps: caps.append((r.request.post_data, r)) if "admin-ajax" in r.url else None)
            try:
                pg.goto(url, wait_until="networkidle", timeout=90000)
            except Exception as e:  # noqa
                log(f"- {e}")
            pg.wait_for_timeout(4000)
            txt = re.sub(r"\s+", " ", pg.inner_text("body"))
            log("- text: " + txt[:900])
            for pd, r in caps:
                try:
                    j = json.loads(r.body())
                    src = [base64.b64decode(x).decode() for x in j.get("source", [])]
                    log(f"- ajax {pd}: count {j.get('count')} first {src[:3]}")
                except Exception as e:  # noqa
                    log(f"- ajax {pd}: {e}")
            try:
                pg.select_option("#sort", "asc"); pg.wait_for_timeout(4000)
                txt = re.sub(r"\s+", " ", pg.inner_text("body")); i = txt.find("Descending")
                log("- oldest first: " + txt[i:i + 600])
            except Exception as e:  # noqa
                log(f"- sort: {str(e)[:100]}")
            pg.close()
        b.close()


def dpcr():
    """IEMOP Daily Pricing Conditions Report: archive depth and what one report holds."""
    import base64
    os.makedirs("diagnostics/apac/myph", exist_ok=True)
    def g(url, data=None, ref=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url, "X-Requested-With": "XMLHttpRequest"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    ajax = "https://www.iemop.ph/wp-admin/admin-ajax.php"
    for pid, page in ((23320, "https://www.iemop.ph/market-reports/daily-pricing-conditions-report/"),
                      (239345, "https://www.iemop.ph/market-reports/monthly-pricing-conditions-report/")):
        section(page)
        for sort in ("desc", "asc"):
            st_, ct, b = g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_reports_files", "sort": sort, "datefilter": "", "page": 1, "post_id": pid}).encode(), ref=page)
            t = b.decode("utf-8", "replace")
            try:
                j = json.loads(t)
                src = j.get("source") or []
                dec = []
                for x in src[:6]:
                    try:
                        dec.append(base64.b64decode(x).decode())
                    except Exception:  # noqa
                        dec.append(str(x))
                log(f"- {sort}: count {j.get('count')} keys {list(j)} files {dec}")
                if sort == "asc" and dec:
                    fu = "https://www.iemop.ph/" + dec[0].split("/var/www/html/", 1)[-1]
                    st_, ct, b2 = g(fu, ref=page)
                    open("diagnostics/apac/myph/oldest_" + fu.rsplit("/", 1)[1], "wb").write(b2)
                    log(f"  oldest file {fu}: {ct} {len(b2)} B")
                if sort == "desc" and dec:
                    fu = "https://www.iemop.ph/" + dec[0].split("/var/www/html/", 1)[-1]
                    st_, ct, b2 = g(fu, ref=page)
                    open("diagnostics/apac/myph/newest_" + fu.rsplit("/", 1)[1], "wb").write(b2)
                    log(f"  newest file {fu}: {ct} {len(b2)} B")
            except Exception as e:  # noqa
                log(f"- {sort}: {type(e).__name__} {str(e)[:120]}; raw {t[:400]!r}")


def dpcr2():
    """IEMOP reports listing: the browser's exact call, its last page, and one old and one new report."""
    os.makedirs("diagnostics/apac/myph", exist_ok=True)
    def g(url, data=None, ref=None):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url, "X-Requested-With": "XMLHttpRequest"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    ajax = "https://www.iemop.ph/wp-admin/admin-ajax.php"
    page = "https://www.iemop.ph/market-reports/daily-pricing-conditions-report/"
    g(page)
    def lst(pg):
        st_, ct, b = g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_reports_files", "sort": "", "datefilter": "", "page": pg, "post_id": 23320}).encode(), ref=page)
        return json.loads(b)
    j = lst(1)
    log(f"- page 1: count {j.get('count')} options {str(j.get('options'))[:300]} files {str(j.get('files'))[:700]}")
    n = int(j.get("count") or 0)
    if n:
        per = max(1, len(j.get("files") or []) or 25)
        last = (n + per - 1) // per
        jl = lst(last)
        log(f"- last page {last}: files {str(jl.get('files'))[:900]}")


def dpcr3():
    """IEMOP daily pricing report: the oldest listed, the download URL, and what the zip holds."""
    import zipfile
    from playwright.sync_api import sync_playwright
    os.makedirs("diagnostics/apac/myph", exist_ok=True)
    ajax = "https://www.iemop.ph/wp-admin/admin-ajax.php"
    page = "https://www.iemop.ph/market-reports/daily-pricing-conditions-report/"
    def g(url, data=None, ref=page):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref, "X-Requested-With": "XMLHttpRequest"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    for pg in (56, 57, 60, 113):
        try:
            j = json.loads(g(ajax, urllib.parse.urlencode({"action": "display_filtered_market_reports_files", "sort": "", "datefilter": "", "page": pg, "post_id": 23320}).encode())[2])
            log(f"- page {pg}: {[f.get('filename') + ' ' + f.get('published_date', '') for f in j.get('files') or []]}")
        except Exception as e:  # noqa
            log(f"- page {pg}: {e}")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, accept_downloads=True)
        pgx = ctx.new_page()
        reqs = []
        pgx.on("request", lambda r: reqs.append((r.method, r.url, r.post_data)) if "ajax" in r.url or "download" in r.url.lower() or r.url.endswith(".zip") else None)
        pgx.goto(page, wait_until="networkidle", timeout=90000)
        pgx.wait_for_timeout(3000)
        hrefs = pgx.eval_on_selector_all("a", "els => els.map(e => [e.textContent.trim().slice(0,40), e.getAttribute('href'), e.getAttribute('onclick'), e.className])")
        log("- anchors with DPCR or download: " + str([h for h in hrefs if 'DPCR' in (h[0] or '') or 'download' in str(h).lower()][:8]))
        try:
            with pgx.expect_download(timeout=60000) as dl:
                pgx.locator("text=DPCR_").first.click()
            d = dl.value
            path = "diagnostics/apac/myph/" + d.suggested_filename
            d.save_as(path)
            log(f"- downloaded {d.url} -> {path}")
            with zipfile.ZipFile(path) as z:
                log("- zip holds: " + str([(i.filename, i.file_size) for i in z.infolist()]))
                for i in z.infolist():
                    if i.filename.lower().endswith((".csv", ".txt")):
                        log(f"  {i.filename}: {z.read(i)[:800]!r}")
        except Exception as e:  # noqa
            log(f"- download: {type(e).__name__} {str(e)[:200]}")
        log("- requests: " + str(reqs[-6:]))
        b.close()


def genprobe():
    """Generation sources for India, South Korea, Malaysia, the Philippines and China: reachable, what format."""
    os.makedirs("diagnostics/apac/gen", exist_ok=True)
    from datetime import date as _d, timedelta as _td
    def g(url, data=None, ref=None, timeout=60):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    def show(name, url, data=None, ref=None, save=None):
        try:
            st_, ct, b = g(url, data, ref)
            log(f"- {name}: HTTP {st_} {ct[:40]} {len(b)} B")
            if save:
                open("diagnostics/apac/gen/" + save, "wb").write(b[:3000000])
            return b
        except Exception as e:  # noqa
            log(f"- {name}: {type(e).__name__} {str(e)[:150]}")
    section("India: Grid-India PSP")
    b = show("grid-india psp page", "https://grid-india.in/en/reports/daily-psp-report", save="gi_psp.html")
    if b:
        t = b.decode("utf-8", "replace")
        log("  links: " + str(sorted(set(re.findall(r'https?://[^"\' ]+\.(?:pdf|xlsx?|xls)', t)))[:10]))
        log("  api-ish: " + str(sorted(set(re.findall(r'(?:/api/[^"\' ]+|webapi[^"\' ]+)', t)))[:10]))
    show("grid-india api reports", "https://webapi.grid-india.in/api/v1/file", data=json.dumps({"_source": "GRDW", "_type": "DAILY_PSP_REPORT", "_fileDate": "2026-27", "_month": "12"}).encode(), save="gi_api.json")
    section("India: CEA daily generation")
    show("cea dgr", "https://cea.nic.in/daily-generation-report/?lang=en", save="cea_dgr.html")
    section("South Korea: EPSIS generation by source")
    b = show("epsis gen page", "https://epsis.kpx.or.kr/epsisnew/selectEkgeEpsMepRealChart.do?menuId=060101", save="epsis_gen.html")
    if b:
        t = b.decode("utf-8", "replace")
        log("  ajax: " + str(sorted(set(re.findall(r"[A-Za-z]+\.ajax", t)))))
    show("data.go.kr hourly by fuel (file page)", "https://www.data.go.kr/data/15081098/fileData.do", save="dgk_15081098.html")
    section("Malaysia: Energy Commission GSO dockets")
    today = _d(2026, 12, 16)
    for k in range(0, 6):
        d = today - _td(days=k)
        u = f"https://www.st.gov.my/contents/{d.year}/GSO/{d.month:02d}/Docket%20{d:%d%m%Y}.pdf"
        if show(f"docket {d}", u, save=f"docket_{d:%Y%m%d}.pdf"):
            break
    show("docket 2022-01-05", "https://www.st.gov.my/contents/2022/GSO/01/Docket%2005012022.pdf", save="docket_20220105.pdf")
    show("docket 2019-06-05", "https://www.st.gov.my/contents/2019/GSO/06/Docket%2005062019.pdf", save="docket_20190605.pdf")
    section("Philippines")
    show("doe 2024 monthly gross generation", "https://doe.gov.ph/sites/default/files/pdf/energy_statistics/10_2023%20Monthly%20Gross%20Generation%20in%20MWh%20%28Separate%20Grid%20and%20Off-Grid%29.pdf", save="doe_2023.pdf")
    b = show("iemop market ops highlights", "https://www.iemop.ph/market-reports/2026-market-operations-highlights/", save="iemop_moh.html")
    section("China: NBS monthly")
    show("nbs release list", "https://www.stats.gov.cn/sj/zxfb/", save="nbs.html")
    show("nbs data api", "https://data.stats.gov.cn/easyquery.htm?m=QueryData&dbcode=hgyd&rowcode=zb&colcode=sj&wds=%5B%5D&dfwds=%5B%7B%22wdcode%22%3A%22zb%22%2C%22valuecode%22%3A%22A03010G%22%7D%5D", save="nbs_api.json")


def genprobe2():
    """Second pass: CEA/NPP daily reports, Malaysia dockets by year, EPSIS generation-by-source page, DOE statistics page."""
    os.makedirs("diagnostics/apac/gen", exist_ok=True)
    def g(url, data=None, ref=None, timeout=60):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    def show(name, url, data=None, ref=None, save=None):
        try:
            st_, ct, b = g(url, data, ref)
            log(f"- {name}: HTTP {st_} {ct[:40]} {len(b)} B")
            if save:
                open("diagnostics/apac/gen/" + save, "wb").write(b[:3000000])
            return b
        except Exception as e:  # noqa
            log(f"- {name}: {type(e).__name__} {str(e)[:150]}")
    section("India: npp.gov.in")
    show("dgr17 2026-12-15", "https://npp.gov.in/public-reports/cea/daily/dgr/15-12-2026/dgr17-2026-12-15.pdf", save="dgr17_20261215.pdf")
    show("dgr17 2023-01-10", "https://npp.gov.in/public-reports/cea/daily/dgr/10-01-2023/dgr17-2023-01-10.pdf", save="dgr17_20230110.pdf")
    for n in (1, 2, 3, 4, 5, 6, 16, 18):
        show(f"dgr{n} 2026-12-15", f"https://npp.gov.in/public-reports/cea/daily/dgr/15-12-2026/dgr{n}-2026-12-15.pdf", save=f"dgr{n}_20261215.pdf")
    b = show("npp daily reports page", "https://npp.gov.in/publishedReports", save="npp_pub.html")
    if b:
        t = b.decode("utf-8", "replace")
        log("  report names: " + str(sorted(set(re.findall(r"(?:Renewable|RES|renewable)[^<]{0,80}", t)))[:15]))
    section("Malaysia: st.gov.my dockets")
    for y, m, d in ((2023, 12, 4), (2024, 6, 5), (2024, 12, 4), (2025, 6, 4), (2025, 12, 3), (2026, 6, 3), (2026, 11, 4)):
        show(f"docket {y}-{m:02d}-{d:02d}", f"https://www.st.gov.my/contents/{y}/GSO/{m:02d}/Docket%20{d:02d}{m:02d}{y}.pdf", save=f"docket_{y}{m:02d}{d:02d}.pdf")
    b = show("st.gov.my search GSO", "https://www.st.gov.my/search?keys=GSO%20Docket", save="st_search.html")
    if b:
        t = b.decode("utf-8", "replace")
        log("  pdf links: " + str(sorted(set(re.findall(r'href="([^"]*(?:[Dd]ocket|GSO)[^"]*)"', t)))[:15]))
    b = show("st.gov.my grid system operation", "https://www.st.gov.my/grid-system-operation", save="st_gso.html")
    if b:
        t = b.decode("utf-8", "replace")
        log("  links: " + str(sorted(set(re.findall(r'href="([^"]*(?:[Dd]ocket|GSO|gso|daily|Daily)[^"]*)"', t)))[:20]))
    section("South Korea: EPSIS")
    b = show("sitemap", "https://epsis.kpx.or.kr/epsisnew/selectEkccSiteMap.do?menuId=090202", save="epsis_sitemap.html")
    if b:
        t = b.decode("utf-8", "replace")
        for m in re.finditer(r'href="([^"]+)"[^>]*>\s*([^<]{1,20})<', t):
            if any(k in m.group(2) for k in ("전원별", "에너지원별", "연료원별", "발전량")):
                log(f"  {m.group(2).strip()}: {m.group(1)}")
    section("Philippines: DOE")
    b = show("doe power statistics", "https://doe.gov.ph/energy-information-resources?q=energy-resources/power-statistics", save="doe_stats.html")
    if b:
        t = b.decode("utf-8", "replace")
        log("  links: " + str(sorted(set(re.findall(r'href="([^"]*(?:[Gg]eneration)[^"]*)"', t)))[:20]))


def genprobe3():
    """Third pass: GSO Malaysia pages in a browser, EPSIS generation/trading by fuel, IEMOP market-data report names, NBS monthly release."""
    from playwright.sync_api import sync_playwright
    os.makedirs("diagnostics/apac/gen", exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for name, url in (("gso_landing", "https://www.gso.org.my/LandingPage.aspx"),
                          ("gso_fuelmix", "https://www.gso.org.my/SystemData/FuelMix.aspx"),
                          ("gso_genprofile", "https://www.gso.org.my/SystemData/SystemGeneration.aspx"),
                          ("epsis_gen_src", "https://epsis.kpx.or.kr/epsisnew/selectEkgeGepTotChart.do?menuId=060101"),
                          ("epsis_trade_fuel", "https://epsis.kpx.or.kr/epsisnew/selectEkmaPtdBftChart.do?menuId=040501"),
                          ("iemop_other", "https://www.iemop.ph/market_data_category/other-data/"),
                          ("iemop_pmrc", "https://www.iemop.ph/market_data_category/pmrc/")):
            section(f"{name}: {url}")
            caps = []
            pg = b.new_page(user_agent=UA)
            pg.on("response", lambda r, caps=caps: caps.append((r.request.method, r.url, r.status, r.request.post_data, r)) if r.request.resource_type in ("xhr", "fetch") else None)
            try:
                pg.goto(url, wait_until="networkidle", timeout=90000)
            except Exception as e:  # noqa
                log(f"- goto: {str(e)[:120]}")
            pg.wait_for_timeout(4000)
            try:
                txt = re.sub(r"\s+", " ", pg.inner_text("body"))
                log("- text: " + txt[:1200])
                links = pg.eval_on_selector_all("a[href]", "els => els.map(e => e.textContent.trim().slice(0,50) + ' -> ' + e.href)")
                keep = [l for l in links if re.search(r"(?i)fuel|mix|generat|data|발전|연료|market-data/", l)]
                log("- links: " + str(keep[:40]))
                open(f"diagnostics/apac/gen/{name}.html", "w").write(pg.content())
            except Exception as e:  # noqa
                log(f"- read: {e}")
            for m, u, st_, pd, r in caps[:15]:
                try:
                    body = r.body()[:400]
                except Exception:  # noqa
                    body = b""
                log(f"  {m} {st_} {u[:160]} post={str(pd)[:160]!r} body={body!r}")
            pg.close()
        b.close()
    section("NBS monthly release search")
    try:
        req = urllib.request.Request("https://www.stats.gov.cn/sj/zxfb/", headers={"User-Agent": UA})
        t = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        log("- energy releases: " + str(re.findall(r'href="([^"]+)"[^>]*>([^<]*能源生产情况[^<]*)<', t)[:5]))
    except Exception as e:  # noqa
        log(f"- nbs: {e}")


def genfour():
    """Korea monthly trading by fuel (grid call); India CEA monthly reports; NBS monthly energy release text."""
    import http.cookiejar
    os.makedirs("diagnostics/apac/gen", exist_ok=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def g(url, data=None, ref=None, timeout=90):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": ref or url, "X-Requested-With": "XMLHttpRequest"})
        with op.open(req, timeout=timeout) as r:
            return r.read()
    section("Korea")
    page = "https://epsis.kpx.or.kr/epsisnew/selectEkmaPtdBftChart.do?menuId=040501"
    g(page)
    for reg in ("1", "0"):
        b = g("https://epsis.kpx.or.kr/epsisnew/selectEkmaPtdBft.ajax", urllib.parse.urlencode({"selYear": "N", "selRegion": reg}).encode(), ref=page)
        open(f"diagnostics/apac/gen/kr_trade_{reg}.txt", "wb").write(b)
        log(f"- region {reg}: {len(b)} B, rows {b.count(b'gridData.push')}")
    i = page.find("x")
    section("India: CEA monthly RE report candidates")
    for u in ("https://cea.nic.in/re-generation-report/?lang=en", "https://cea.nic.in/renewable-generation-report/?lang=en",
              "https://cea.nic.in/monthly-renewable-generation-report/?lang=en", "https://cea.nic.in/executive-summary-report/?lang=en"):
        try:
            t = g(u).decode("utf-8", "replace")
            pdfs = sorted(set(re.findall(r'https?://[^"\' ]+\.pdf', t)))
            log(f"- {u}: {len(t)} chars, {len(pdfs)} pdfs: {pdfs[:6]}")
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:100]}")
    for u in ("https://cea.nic.in/wp-content/uploads/resd/2026/08/Monthly_RE_Generation_report_August_2026.pdf",
              "https://cea.nic.in/wp-content/uploads/resd/2026/12/Monthly_RE_Generation_report_November_2026.pdf",
              "https://cea.nic.in/wp-content/uploads/resd/2026/11/Monthly_RE_Generation_report_October_2026.pdf"):
        try:
            b = g(u)
            open("diagnostics/apac/gen/" + u.rsplit("/", 1)[1], "wb").write(b)
            log(f"- {u}: {len(b)} B")
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:100]}")
    for d in ("30-11-2026", "31-10-2026", "31-03-2023"):
        dd, mm, yy = d.split("-")
        u = f"https://npp.gov.in/public-reports/cea/daily/dgr/{d}/dgr17-{yy}-{mm}-{dd}.pdf"
        try:
            b = g(u)
            open(f"diagnostics/apac/gen/dgr17_{yy}{mm}{dd}.pdf", "wb").write(b)
            log(f"- {u}: {len(b)} B")
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:100]}")
    section("NBS")
    try:
        t = g("https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966079.html").decode("utf-8", "replace")
        open("diagnostics/apac/gen/nbs_nov.html", "w").write(t)
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
        i = txt.find("发电")
        log("- text: " + txt[i - 200:i + 1500])
        log("- images/tables: " + str(re.findall(r'<img[^>]+src="([^"]+)"', t)[:5]) + f" tables {t.count('<table')}")
    except Exception as e:  # noqa
        log(f"- nbs: {e}")


def ceaapi():
    """How cea.nic.in's report pages list their PDFs (the api/dashboardReports links), for the monthly RE report."""
    def g(url, data=None, ref=None, ctype=None):
        h = {"User-Agent": UA, "Referer": ref or "https://cea.nic.in/"}
        if ctype:
            h["Content-Type"] = ctype
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=90) as r:
            return r.read().decode("utf-8", "replace")
    for u in ("https://cea.nic.in/reports/?lang=en", "https://cea.nic.in/renewable-generation-report/?lang=en", "https://cea.nic.in/resd/?lang=en"):
        try:
            t = g(u)
            log(f"- {u}: {len(t)} chars; api: {sorted(set(re.findall(r'(?:https://cea.nic.in)?/api/[A-Za-z0-9_/.-]+', t)))[:15]}")
            log("  scripts: " + str(sorted(set(re.findall(r'<script[^>]+src=\"([^\"]+)', t)))[:12]))
            log("  RE links: " + str(sorted(set(re.findall(r'href=\"([^\"]*(?:renew|RE_Gen|resd)[^\"]*)', t, re.I)))[:15]))
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:100]}")


def gensix():
    """CEA's new site: the API its pages use to list reports; NBS English press-release list and one industrial-production table."""
    def g(url, ref=None):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref or url, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    section("CEA")
    for u in ("https://cea.nic.in/", "https://cea.nic.in/en", "https://cea.nic.in/api/dashboardReports/view-pdf/en/0a6d049b-9b6d-49e1-8411-0c11979cfc80"):
        try:
            st_, ct, b = g(u)
            t = b.decode("utf-8", "replace")
            log(f"- {u}: HTTP {st_} {ct[:30]} {len(b)} B")
            if "html" in ct:
                js = sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', t)))
                log(f"  js: {js[:12]}")
                for j in js[:12]:
                    ju = j if j.startswith("http") else "https://cea.nic.in" + (j if j.startswith("/") else "/" + j)
                    try:
                        _, _, jb = g(ju)
                        jt = jb.decode("utf-8", "replace")
                        apis = sorted(set(re.findall(r'["\'`](/?api/[A-Za-z0-9_/.${}?=&-]+)', jt)))
                        if apis:
                            log(f"  {ju}: {apis[:40]}")
                    except Exception as e:  # noqa
                        log(f"  {ju}: {type(e).__name__}")
            elif "pdf" in ct:
                open("diagnostics/apac/gen/cea_api_sample.pdf", "wb").write(b)
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:120]}")
    section("NBS English")
    try:
        st_, ct, b = g("https://www.stats.gov.cn/english/PressRelease/")
        t = b.decode("utf-8", "replace")
        rel = re.findall(r'href="([^"]+)"[^>]*>\s*([^<]*Industrial Production Operation[^<]*)<', t)
        log(f"- list: HTTP {st_}, industrial releases on page 1: {rel[:4]}; pages: {sorted(set(re.findall(r'index_(\d+)\.html', t)))[-3:]}")
        st_, ct, b = g("https://www.stats.gov.cn/english/PressRelease/202512/t20251218_1962111.html")
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", b.decode("utf-8", "replace")))
        i = t.find("Thermal Power")
        log("- table: " + t[i - 300:i + 700])
    except Exception as e:  # noqa
        log(f"- nbs: {type(e).__name__} {str(e)[:120]}")


def genseven():
    """CEA homepage links to reports (renewables, executive summary); NBS English press-release list paging."""
    def g(url, ref=None):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref or url})
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    section("CEA homepage links")
    st_, ct, b = g("https://cea.nic.in/")
    t = b.decode("utf-8", "replace")
    open("diagnostics/apac/gen/cea_home.html", "w").write(t)
    links = sorted(set(re.findall(r'href="([^"]+)"', t)))
    keep = [l for l in links if re.search(r"(?i)report|renew|generation|summary|resd|opm|monthly", l)]
    log(f"- {len(links)} links; report-ish: {keep[:60]}")
    for l in keep:
        if re.search(r"(?i)renew|re-gen|resd", l):
            u = l if l.startswith("http") else "https://cea.nic.in" + (l if l.startswith("/") else "/" + l)
            try:
                st_, ct, b = g(u, ref="https://cea.nic.in/")
                tt = b.decode("utf-8", "replace")
                pdfs = sorted(set(re.findall(r'(?:https?://cea\.nic\.in)?/[^"\' ]+\.pdf|api/dashboardReports/[^"\' ]+', tt)))
                log(f"  {u}: HTTP {st_} {len(b)} B; pdfs {pdfs[:8]}; api {sorted(set(re.findall(r'api/[A-Za-z]+/[A-Za-z/-]+', tt)))[:10]}")
            except Exception as e:  # noqa
                log(f"  {u}: {type(e).__name__} {str(e)[:80]}")
    section("NBS English list paging")
    for u in ("https://www.stats.gov.cn/english/PressRelease/index_1.html", "https://www.stats.gov.cn/english/PressRelease/index_10.html"):
        try:
            st_, ct, b = g(u)
            t = b.decode("utf-8", "replace")
            log(f"- {u}: HTTP {st_}; industrial: {re.findall(r'href=\"([^\"]+)\"[^>]*>\s*([^<]*Industrial Production Operation[^<]*)<', t)[:3]}")
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:80]}")


def geneight():
    """CEA reports dashboard: renewable generation (10068) and executive summary (10071) listings, from GitHub."""
    def g(url, ref="https://cea.nic.in/"):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref, "Accept": "text/html,application/json,*/*"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    for sid in ("10068", "10071", "10082"):
        u = f"https://cea.nic.in/reports/dashboardView?headingId=107&subHeadingId=1003&subSubHeadingId={sid}&lang=en"
        try:
            st_, ct, b = g(u)
            t = b.decode("utf-8", "replace")
            open(f"diagnostics/apac/gen/cea_dash_{sid}.html", "w").write(t)
            log(f"- {sid}: HTTP {st_} {len(b)} B; pdf/api: {sorted(set(re.findall(r'(?:view-pdf|download|api)/[^\"\' <]+', t)))[:12]}")
            log("  text: " + re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[3000:4200])
        except Exception as e:  # noqa
            log(f"- {sid}: {type(e).__name__} {str(e)[:120]}")


def genning():
    """CEA monthly RE report downloads: PDF and Excel for recent months, PDF for an old one."""
    import html as _h
    def g(url, ref="https://cea.nic.in/reports/dashboardView?headingId=107&subHeadingId=1003&subSubHeadingId=10068&lang=en"):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("content-type", ""), r.headers.get("content-disposition", ""), r.read()
    st_, ct, cd, b = g("https://cea.nic.in/reports/dashboardView?headingId=107&subHeadingId=1003&subSubHeadingId=10068&lang=en", ref="https://cea.nic.in/")
    t = b.decode("utf-8", "replace")
    rows = []
    for r in re.findall(r'<tr class="report-item"[^>]*data-date="([^"]+)"[^>]*>(.*?)</tr>', t, re.S):
        name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.findall(r'report-name-cell">(.*?)</td>', r[1], re.S)[0])).strip()
        pdf = re.findall(r'download-pdf/en/([0-9a-f-]{36})', r[1])
        xls = re.findall(r'download-excel/en/([0-9a-f-]{36})', r[1])
        rows.append((r[0], name, pdf[:1], xls[:1]))
    log(f"- {len(rows)} rows; names: {sorted(set(n for _, n, _, _ in rows))}")
    log(f"- with excel: {[(d, n) for d, n, p, x in rows if x][:12]}")
    want = [r for r in rows if r[1] == "Monthly Renewable Energy Generation"][:2] + [r for r in rows if r[0] in ("2019-06", "2022-06")]
    for d, n, pdf, xls in want:
        for kind, tok in (("pdf", pdf), ("excel", xls)):
            if not tok:
                continue
            try:
                st_, ct, cd, b = g(f"https://cea.nic.in/api/dashboardReports/download-{kind}/en/{tok[0]}")
                fn = f"cea_re_{d}_{re.sub(r'\\W', '', n)[:20]}.{ 'pdf' if 'pdf' in ct else 'xlsx' if 'sheet' in ct or 'excel' in ct else 'bin'}"
                open("diagnostics/apac/gen/" + fn, "wb").write(b)
                log(f"- {d} {n} {kind}: HTTP {st_} {ct[:50]} {cd[:60]} {len(b)} B -> {fn}")
            except Exception as e:  # noqa
                log(f"- {d} {n} {kind}: {type(e).__name__} {str(e)[:100]}")


def genten():
    """History depth: India DGR subreport 17 at older month-ends; NBS English Industrial Production releases."""
    os.makedirs("diagnostics/apac/gen", exist_ok=True)
    def g(url, ref=None):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref or url})
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    for d in ("2016-04-30", "2017-03-31", "2018-03-31", "2019-04-30", "2020-12-31", "2022-06-30"):
        y, m, dd = d.split("-")
        u = f"https://npp.gov.in/public-reports/cea/daily/dgr/{dd}-{m}-{y}/dgr17-{d}.pdf"
        try:
            st_, ct, b = g(u)
            open(f"diagnostics/apac/gen/dgr17_{y}{m}{dd}.pdf", "wb").write(b)
            log(f"- dgr17 {d}: HTTP {st_} {ct[:30]} {len(b)} B")
        except Exception as e:  # noqa
            log(f"- dgr17 {d}: {type(e).__name__} {str(e)[:100]}")
    found = []
    for i in range(0, 40):
        u = "https://www.stats.gov.cn/english/PressRelease/" + ("index.html" if i == 0 else f"index_{i}.html")
        try:
            st_, ct, b = g(u)
        except Exception as e:  # noqa
            log(f"- list {i}: {type(e).__name__} {str(e)[:80]}"); break
        t = b.decode("utf-8", "replace")
        items = re.findall(r'href="([^"]+)"[^>]*>([^<]*(?:Industrial Production|Value Added of the Industr)[^<]*)<', t)
        found += [(i, h, re.sub(r"\s+", " ", n).strip()) for h, n in items]
        if i and not re.search(r"t20\d{6}_", t):
            break
    log(f"- NBS: {len(found)} releases; oldest: {found[-6:]}")
    log(f"- NBS newest: {found[:3]}")
    if found:
        pg, h, n = found[-1]
        base = "https://www.stats.gov.cn/english/PressRelease/"
        u = h if h.startswith("http") else base + h.lstrip("./")
        try:
            st_, ct, b = g(u)
            open("diagnostics/apac/gen/nbs_oldest.html", "wb").write(b)
            t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))
            j = t.find("Electricity")
            log(f"- oldest {n}: {t[j-200:j+600] if j >= 0 else 'no Electricity row'}")
        except Exception as e:  # noqa
            log(f"- oldest: {type(e).__name__}")
    open("diagnostics/apac/gen/nbs_list.txt", "w").write("\n".join(f"{a}\t{b}\t{c}" for a, b, c in found))


def genelev():
    """Samples that the India/China monthly parsers missed."""
    os.makedirs("diagnostics/apac/gen", exist_ok=True)
    sys.path.insert(0, "scripts")
    import fetch_apac_gen_monthly as F
    reps = F.cea_re_reports()
    for k in ("2026-04", "2021-06", "2020-09", "2018-10", "2022-02"):
        try:
            b = F.http_get("https://cea.nic.in/api/dashboardReports/download-pdf/en/" + reps[k], ref=F.CEA_RE_LIST)
            open(f"diagnostics/apac/gen/re_{k}.txt", "w").write(F.pdf_text(b))
            log(f"- RE {k}: {len(b)} B")
        except Exception as e:  # noqa
            log(f"- RE {k}: {type(e).__name__} {str(e)[:100]}")
    for u, fn in ((F.NBS_LIST + "index.html", "nbs_index.html"), (F.NBS_LIST + "index_1.html", "nbs_index1.html"),
                  ("https://www.stats.gov.cn/english/PressRelease/202611/t20261117_1965883.html", "nbs_oct2026.html")):
        try:
            b = F.http_get(u, ref=F.NBS_LIST)
            open("diagnostics/apac/gen/" + fn, "wb").write(b)
            log(f"- {fn}: {len(b)} B")
        except Exception as e:  # noqa
            log(f"- {fn}: {type(e).__name__}")


def gentwelve():
    """NBS Chinese releases: list pages of /sj/zxfb/, the industrial-production and energy-production releases,
    and whether each year's release has thermal/hydro/nuclear/wind/solar output in 100 million kWh."""
    os.makedirs("diagnostics/apac/gen/nbscn", exist_ok=True)
    base = "https://www.stats.gov.cn/sj/zxfb/"
    def g(url):
        for i in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": base, "Accept-Language": "zh-CN,zh;q=0.9"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.read()
            except Exception as e:  # noqa
                last = e
                time.sleep(3 * (i + 1))
        raise last
    found, bad = [], 0
    for i in range(0, 200):
        u = base + ("index.html" if i == 0 else f"index_{i}.html")
        try:
            t = g(u).decode("utf-8", "replace")
        except Exception as e:  # noqa
            log(f"- list {i}: {type(e).__name__} {str(e)[:80]}")
            bad += 1
            if bad >= 3:
                break
            continue
        items = re.findall(r'href="([^"]+t20\d{6}_\d+\.html)"[^>]*>\s*([^<]{4,80}?)\s*<', t)
        if i == 0:
            log(f"- page 0 sample: {items[:5]}")
        for h, n in items:
            if re.search(r"工业生产|能源生产", n):
                found.append((i, h, n.strip()))
        if not items:
            log(f"- list {i}: no items"); break
        time.sleep(0.8)
    open("diagnostics/apac/gen/nbscn/list.txt", "w").write("\n".join(f"{a}\t{b}\t{c}" for a, b, c in found))
    log(f"- {len(found)} releases; last pages: {found[-4:]}")
    # one industrial and one energy release per year, January-February excluded
    seen = set()
    for pg, h, n in found:
        y = re.findall(r"(20\d{2})年", n)
        kind = "ind" if "工业生产" in n else "ene"
        if not y or (y[0], kind) in seen or "1—2月" in n or "1-2月" in n:
            continue
        seen.add((y[0], kind))
        u = h if h.startswith("http") else base + h.lstrip("./")
        try:
            b = g(u)
        except Exception as e:  # noqa
            log(f"- {n}: {type(e).__name__}"); continue
        fn = f"diagnostics/apac/gen/nbscn/{y[0]}_{kind}.html"
        open(fn, "wb").write(b)
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))
        j = t.find("火电")
        log(f"- {n}: {u} | {t[j-120:j+260] if j >= 0 else 'no 火电'}")


def genthirteen():
    """NBS Chinese industrial value-added releases (主要工业产品产量 table): which years have 火电/水电/... rows."""
    os.makedirs("diagnostics/apac/gen/nbscn", exist_ok=True)
    base = "https://www.stats.gov.cn/sj/zxfb/"
    def g(url):
        for i in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": base, "Accept-Language": "zh-CN,zh;q=0.9"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.read()
            except Exception as e:  # noqa
                last = e
                time.sleep(3 * (i + 1))
        raise last
    found, seen = [], set()
    for i in range(0, 67):
        try:
            t = g(base + ("index.html" if i == 0 else f"index_{i}.html")).decode("utf-8", "replace")
        except Exception as e:  # noqa
            log(f"- list {i}: {type(e).__name__}"); continue
        for h, n in re.findall(r'href="([^"]+t20\d{6}_\d+\.html)"[^>]*>\s*([^<]{4,80}?)\s*<', t):
            if "规模以上工业增加值" in n and h not in seen:
                seen.add(h); found.append((h, n.strip()))
        time.sleep(0.6)
    log(f"- {len(found)} industrial releases: newest {found[:1]}, oldest {found[-3:]}")
    open("diagnostics/apac/gen/nbscn/ind_list.txt", "w").write("\n".join(f"{a}\t{b}" for a, b in found))
    picks = [x for x in found if re.search(r"(2022年0?6|2022年1[01]|2023年0?6|2023年1[01]|2024年0?[3-6])月", x[1])]
    for h, n in picks[:10] + found[-2:]:
        u = h if h.startswith("http") else base + h.lstrip("./")
        try:
            b = g(u)
        except Exception as e:  # noqa
            log(f"- {n}: {type(e).__name__}"); continue
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))
        open("diagnostics/apac/gen/nbscn/ind_" + re.sub(r"\D", "", n)[:6] + ".html", "wb").write(b)
        j = t.find("发电量")
        log(f"- {n}: tables {len(re.findall('<table', b.decode('utf-8', 'replace')))}, 火电 {t.count('火电')}, imgs {len(re.findall('<img', b.decode('utf-8', 'replace')))} | {t[j-60:j+260] if j >= 0 else 'no 发电量'}")


def cecone():
    """China Electricity Council site: homepage, a detail page and the scripts behind them (API endpoints)."""
    os.makedirs("diagnostics/apac/gen/cec", exist_ok=True)
    def g(url, ref="https://www.cec.org.cn/"):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref, "Accept-Language": "zh-CN,zh;q=0.9"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    urls = ["https://www.cec.org.cn/", "https://www.cec.org.cn/detail/index.html?3-306014",
            "https://www.cec.org.cn/menu/index.html?224", "https://www.cec.org.cn/sitemap.xml"]
    js = set()
    for u in urls:
        try:
            st_, ct, b = g(u)
            t = b.decode("utf-8", "replace")
            fn = "diagnostics/apac/gen/cec/" + re.sub(r"\W+", "_", u.split("cec.org.cn")[1])[:40] + ".html"
            open(fn, "w").write(t)
            js |= set(re.findall(r'src="([^"]+\.js[^"]*)"', t))
            log(f"- {u}: HTTP {st_} {ct[:30]} {len(b)} B; menu links: {sorted(set(re.findall(r'menu/index.html\?(\d+)', t)))[:40]}")
            log("  text: " + re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:600])
        except Exception as e:  # noqa
            log(f"- {u}: {type(e).__name__} {str(e)[:100]}")
    for j in sorted(js)[:25]:
        u = j if j.startswith("http") else "https://www.cec.org.cn" + ("" if j.startswith("/") else "/") + j.lstrip("./")
        try:
            st_, ct, b = g(u)
            t = b.decode("utf-8", "replace")
            api = sorted(set(re.findall(r'["\'](/?[a-zA-Z\-_/]*(?:api|mcms|cms|content|list|detail|search)[a-zA-Z\-_/.]*)["\']', t)))
            log(f"- js {u}: {len(b)} B; endpoints: {api[:30]}")
            open("diagnostics/apac/gen/cec/" + re.sub(r"\W+", "_", j)[-50:] + ".txt", "w").write(t[:400000])
        except Exception as e:  # noqa
            log(f"- js {u}: {type(e).__name__}")


def gapsone():
    """IEMOP Daily Pricing Conditions Report zips (direct and md_file links); India's daily fuel report around the gaps."""
    import base64
    os.makedirs("diagnostics/apac/gaps", exist_ok=True)
    def g(url, ref):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref})
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    ref = "https://www.iemop.ph/market-reports/daily-pricing-conditions-report/"
    for d in ("20261215", "20260301", "20251001", "20250602", "20250601", "20250101"):
        path = f"/var/www/html/wp-content/uploads/downloads/reports/daily-pricing-conditions-report/DPCR_{d}.zip"
        for name, u in (("direct", "https://www.iemop.ph" + path.replace("/var/www/html", "")),
                        ("md_file", ref + "?md_file=" + base64.b64encode(path.encode()).decode())):
            try:
                st_, ct, b = g(u, ref)
                log(f"- DPCR {d} {name}: HTTP {st_} {ct[:40]} {len(b)} B {b[:4]!r}")
                if b[:2] == b"PK":
                    open(f"diagnostics/apac/gaps/DPCR_{d}.zip", "wb").write(b)
                    break
            except Exception as e:  # noqa
                log(f"- DPCR {d} {name}: {type(e).__name__} {str(e)[:80]}")
    # India: which daily fuel reports exist from 20 Mar to 3 Jun 2020, and Nov/Dec 2018 month ends
    have = []
    import datetime as _dt
    days = [_dt.date(2020, 3, 20) + _dt.timedelta(days=i) for i in range(76)] + [_dt.date(2018, 11, 28) + _dt.timedelta(days=i) for i in range(5)]
    for d in days:
        u = f"https://npp.gov.in/public-reports/cea/daily/dgr/{d:%d-%m-%Y}/dgr17-{d:%Y-%m-%d}.pdf"
        try:
            st_, ct, b = g(u, "https://npp.gov.in/publishedReports")
            ok = b[:4] == b"%PDF"
            have.append(f"{d}:{'pdf' if ok else ct[:15]}")
            if ok and d.day in (1, 2, 28, 29, 30, 31):
                open(f"diagnostics/apac/gaps/dgr17_{d:%Y%m%d}.pdf", "wb").write(b)
        except Exception as e:  # noqa
            have.append(f"{d}:{getattr(e, 'code', type(e).__name__)}")
    log("- DGR17: " + " ".join(have))


def gapstwo():
    """IEMOP direct file paths further back: LWAP, regional summaries (RTDREG), clearing prices (MP), settlement prices."""
    os.makedirs("diagnostics/apac/gaps", exist_ok=True)
    base = "https://www.iemop.ph/wp-content/uploads/downloads/data/"
    def g(url):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.iemop.ph/the-market/market-data/"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.read()
    fams = [("finallwap/final_lwap_{d}.csv", "lwapf"), ("origlwap/original_lwap_{d}.csv", "lwapo"), ("RTDREG/RTDREG_{d}.csv", "rtdreg"),
            ("MP/MP_{d}.csv", "mp"), ("stlprice/STLPRICE_{d}0000.zip", "stl")]
    for d in ("20261216", "20260216", "20260115", "20251015", "20250615", "20240615", "20230615", "20210615"):
        for pat, nm in fams:
            u = base + pat.format(d=d)
            try:
                st_, b = g(u)
                log(f"- {nm} {d}: HTTP {st_} {len(b)} B | {b[:160]!r}")
                if d in ("20261216", "20250615", "20230615"):
                    open(f"diagnostics/apac/gaps/{nm}_{d}" + (".zip" if b[:2] == b"PK" else ".csv"), "wb").write(b)
            except Exception as e:  # noqa
                log(f"- {nm} {d}: {getattr(e, 'code', type(e).__name__)}")


def gapsthree():
    """CEA Executive Summary reports for Mar-May 2020 (and Nov 2018): generation by fuel?"""
    os.makedirs("diagnostics/apac/gaps", exist_ok=True)
    sys.path.insert(0, "scripts")
    import fetch_apac_gen_monthly as F
    lst = "https://cea.nic.in/reports/dashboardView?headingId=107&subHeadingId=1003&subSubHeadingId=10071&lang=en"
    t = F.http_get(lst, ref="https://cea.nic.in/").decode("utf-8", "replace")
    toks = {}
    for k, row in re.findall(r'<tr class="report-item"[^>]*data-date="(\d{4}-\d{2})"[^>]*>(.*?)</tr>', t, re.S):
        tk = re.findall(r"download-pdf/en/([0-9a-f-]{36})", row)
        if tk:
            toks.setdefault(k, tk[0])
    log(f"- exec summaries: {len(toks)} ({min(toks)} to {max(toks)})")
    for k in ("2020-04", "2020-05", "2020-03", "2020-06", "2018-11"):
        if k not in toks:
            log(f"- {k}: not listed"); continue
        try:
            b = F.http_get("https://cea.nic.in/api/dashboardReports/download-pdf/en/" + toks[k], ref=lst)
            tx = F.pdf_text(b)
            open(f"diagnostics/apac/gaps/exec_{k}.txt", "w").write(tx)
            log(f"- {k}: {len(b)} B, {len(tx)} chars; lines with Coal: {[l.strip()[:150] for l in tx.splitlines() if re.search(r'(?i)coal|lignite|thermal', l)][:6]}")
        except Exception as e:  # noqa
            log(f"- {k}: {type(e).__name__} {str(e)[:80]}")

def main():
    log(f"# APAC source check {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    which = sys.argv[1] if len(sys.argv) > 1 else "gen"
    fns = {"gen": (jkm, gen_nem, gen_wem, gen_nz, gen_sg), "prices": (jepx, nem, wem, nz, sg, ecb), "nemscada": (nem_scada,), "wafac": (wa_fac,), "wadpv": (wa_dpv,), "china": (cn_discover, cn_sites), "chinatwo": (cn_explore,), "chinathree": (cn_stategrid,), "jkmmodes": (jkm_modes,), "jpgen": (jp_gen,), "jpgentwo": (jp_gen2,), "jpgenthree": (jp_gen3,), "jpgenfour": (jp_gen4,), "jpgenfive": (jp_gen5,), "jpdebug": (jp_debug,), "jpkansai": (jp_kansai,), "newc": (newc,), "longhist": (longhist,), "longhisttwo": (longhist2,), "fixmonthly": (fixmonthly,), "metidebug": (metidebug,), "india": (india,), "indiatwo": (indiatwo,), "iex": (iex,), "iextest": (iextest,), "iexdebug": (iexdebug,), "gzpec": (gzpec,), "dcc": (dcc,), "mevr": (mevr,), "mevrhtml": (mevrhtml,), "nengapp": (nengapp,), "nengsearch": (nengapp2,), "mysteel": (mysteel,), "mysteelday": (mysteel2,), "krsmp": (krsmp,), "krsmptwo": (krsmp2,), "krhist": (krhist,), "krhisttwo": (krhist2,), "krhistthree": (krhist3,), "krjeju": (krhist4,), "smpmyph": (smpmyph,), "phmydepth": (smpmyphtwo,), "phreports": (phmore,), "phrepbrowser": (phrep,), "dpcrdepth": (dpcr,), "dpcrlist": (dpcr2,), "dpcrfile": (dpcr3,), "genprobe": (genprobe,), "gensecond": (genprobe2,), "genthird": (genprobe3,), "genfour": (genfour,), "ceaapi": (ceaapi,), "gensix": (gensix,), "genseven": (genseven,), "geneight": (geneight,), "genning": (genning,), "genten": (genten,), "genelev": (genelev,), "gentwelve": (gentwelve,), "genthirteen": (genthirteen,), "cecone": (cecone,), "gapsone": (gapsone,), "gapstwo": (gapstwo,), "gapsthree": (gapsthree,), "energydc": (energydc,), "toutwo": (tou2,), "edcmap": (edcmap,), "edcusage": (edcusage,), "edcmore": (edcmore,)}[which]
    for fn in fns:
        try:
            fn()
        except Exception:
            log(traceback.format_exc())
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "source_check.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(REPORT) + "\n")


if __name__ == "__main__":
    main()

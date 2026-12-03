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


def main():
    log(f"# APAC source check {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    for fn in (sg3,):
        try:
            fn()
        except Exception:
            log(traceback.format_exc())
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "source_check.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(REPORT) + "\n")


if __name__ == "__main__":
    main()

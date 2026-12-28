"""China time-of-use tariffs (industrial & commercial) for the APAC "China tariffs" tab.

Source: energydc.cn (智电DC), which compiles each region's TOU tariff from the provincial price notices and the
grid companies' monthly agency-purchase (代理购电) announcements. A visitor without an account sees the tariff for
the current month; the full history is a paid download. This script therefore collects one day at a time, as a
visitor would: it opens each region's page, then the page for each pricing method x voltage level for that date,
and keeps the tariff record the page itself loads. Run daily, the months build up from December 2026.

Storage (site/data/cn_tariffs.json) keeps each distinct schedule once per month, with the dates it applied:
  months[YYYY-MM][region][cost-voltage] = [   (or usage:cost-voltage where a region splits general commercial (9)
                                              and large industrial (10) instead of industrial & commercial (24)){pr: {T,P,N,V,D: CNY/kWh}, q: 96 quarter-hour period codes,
                                           dem: CNY/kW-month, cap: CNY/kVA-month, avg, win, pol, days: [...]}]
Period codes: T super-peak (尖峰), P peak (高峰), N flat (平), V valley (低谷), D deep valley (深谷), ? not stated.

  python scripts/fetch_cn_tariffs.py --out /tmp/cn_day.json [--date 2026-12-15] [--regions shanxi,anhui]
  python scripts/fetch_cn_tariffs.py --merge /tmp/cn_day.json
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

OUT = os.path.join(os.path.dirname(__file__), "..", "site", "data", "cn_tariffs.json")
BASE = "https://energydc.cn"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
CST = timezone(timedelta(hours=8))
# energydc's own ids and URL slugs (from its page script): 9 is general commercial, 10 large industrial
USAGE = {24: "industrial-commercial-power", 18: "commercial-power", 35: "commercial-others-power",
         9: "general-commercial-power", 10: "large-industrial-power"}
SKIP_USAGE = {39}   # 转供电主体的终端用户 (end users behind a resale supplier, Hebei South): not a tariff of its own
PLAIN = {24, 18, 35}   # one business category (Fujian calls it 工商业, Hainan 工商业及其他用电): stored without a prefix
COST = {11: "single-part-tariff", 12: "two-part-tariff"}
VOLT = {13: "voltage-under-1kv", 19: "voltage-1-to-10kv-20kv", 20: "voltage-1-10kv", 14: "voltage-10kv",
        52: "voltage-10kv-gggj", 51: "voltage-10kv-ggdj", 60: "voltage-20kv", 15: "voltage-35kv", 29: "voltage-above-35kv",
        32: "voltage-35-below-110kv", 38: "voltage-under-35kv", 49: "voltage-35-to-under-110kv", 21: "voltage-35-110kv",
        37: "voltage-66kv", 16: "voltage-110kv", 36: "voltage-110kv-66kv", 40: "voltage-110-220kv",
        50: "voltage-110-to-under-220kv", 31: "voltage-110-below-220kv", 22: "voltage-above-110kv", 33: "voltage-220kv",
        34: "voltage-220kv-330kv", 17: "voltage-above-220kv", 41: "voltage-330kv", 61: "voltage-above-220kv-330kv"}
CODE = {"top": "T", "peak": "P", "normal": "N", "valley": "V", "deep": "D"}
META = {
    "source": "energydc.cn (智电DC), compiled from provincial price notices and the grid companies' monthly "
              "agency-purchase price announcements (国家电网 / 南方电网 / 内蒙古电力)",
    "url": "https://energydc.cn/query",
    "usage": {"24": "Industrial & commercial (工商业用电)", "18": "Industrial & commercial (工商业, Fujian)",
              "35": "Industrial & commercial and other (工商业及其他用电, Hainan)", "9": "General commercial (一般工商业用电)",
              "10": "Large industrial (大工业用电)"},
    "cost": {"11": "Single-part (单一制)", "12": "Two-part (两部制)"},
    "voltage": {"13": "<1 kV", "19": "1-10(20) kV", "20": "1-10 kV", "14": "10 kV", "52": "10 kV (high-side metering)",
                "51": "10 kV (low-side metering)", "60": "20 kV", "15": "35 kV", "29": "35 kV and above", "32": "35 to below 110 kV",
                "38": "below 35 kV", "49": "35 to below 110 kV", "21": "35-110 kV", "37": "66 kV", "16": "110 kV",
                "36": "110 (66) kV", "40": "110-220 kV", "50": "110 to below 220 kV", "31": "110 to below 220 kV",
                "22": "110 kV and above", "33": "220 kV", "34": "220 (330) kV", "17": "≥220 kV", "41": "330 kV",
                "61": "220 (330) kV and above"},
    "periods": {"T": "Super-peak (尖峰)", "P": "Peak (高峰)", "N": "Flat (平段)", "V": "Valley (低谷)",
                "D": "Deep valley (深谷)", "?": "Not stated"},
    "note": "Energy prices in CNY/kWh include the agency purchase price, transmission and distribution, "
            "system operation charges and government funds as published for agency-purchase customers. "
            "Demand charge CNY/kW-month, capacity charge CNY/kVA-month (two-part only).",
}


def log(*a):
    print(*a, flush=True)


def num(x):
    try:
        return round(float(x), 8) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


def quarters(stage):
    """96 quarter-hour period codes from the page's stage field ({"top": "[\"17:00-20:00\"]", ...})."""
    q = ["?"] * 96
    try:
        st = json.loads(stage) if isinstance(stage, str) else (stage or {})
    except ValueError:
        return "".join(q)
    for key, code in CODE.items():
        spans = st.get(key) or "[]"
        try:
            spans = json.loads(spans) if isinstance(spans, str) else spans
        except ValueError:
            spans = []
        for sp in spans or []:
            m = re.match(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", sp)
            if not m:
                continue
            a = int(m.group(1)) * 4 + int(m.group(2)) // 15
            b = int(m.group(3)) * 4 + int(m.group(4)) // 15
            rng = range(a, b) if b > a else list(range(a, 96)) + list(range(0, b))
            for i in rng:
                if 0 <= i < 96:
                    q[i] = code
    return "".join(q)


def record(r):
    pr = {CODE[k]: num(r.get(k)) for k in CODE if num(r.get(k)) is not None}
    return {"pr": pr, "q": quarters(r.get("stage")), "dem": num(r.get("demand")), "cap": num(r.get("capacity")),
            "avg": num(r.get("average")), "win": [r.get("startTime"), r.get("endTime")], "pol": r.get("policyUuid")}


def collect(day, only=None):
    from playwright.sync_api import sync_playwright
    import urllib.request
    try:
        req = urllib.request.Request(BASE + "/sitemap/sitemap_query_regions.xml", headers={"User-Agent": UA})
        sm = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        slugs = [u.rsplit("/", 1)[1] for u in re.findall(r"<loc>([^<]+)</loc>", sm) if "/query/" in u]
    except Exception as e:   # energydc dropped this sitemap on 25 Dec 2026: fall back to the regions already collected
        slugs = []
        print("region sitemap unavailable:", e)
    if not slugs:
        known = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "data", "cn_tariffs.json")
        slugs = list((json.load(open(known, encoding="utf-8")).get("regions") or {}).keys())
        print(f"using the {len(slugs)} regions already in cn_tariffs.json")
    if only:
        slugs = [s for s in slugs if s in only]
    ts = int(datetime(day.year, day.month, day.day, tzinfo=CST).timestamp())
    out = {"date": day.isoformat(), "regions": {}, "tariffs": {}, "unknown": [], "failed": []}
    t0 = time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000}, timezone_id="Asia/Shanghai",
                            locale="zh-CN")
        pg = ctx.new_page()
        seen = {}

        def on_resp(r):
            u = r.url
            if "/edc/api/v1/" not in u:
                return
            try:
                body = json.loads(r.request.post_data or "{}")
            except ValueError:
                body = {}
            try:
                js = r.json()
            except Exception:  # noqa
                return
            if u.endswith("/eprice/price-list"):
                seen[("pl", body.get("usage"), body.get("cost"), body.get("voltage"))] = js   # the page dates its call differently by route
            elif u.endswith("/base/region-division"):
                seen["rd"] = js
            elif u.endswith("/base/price-options"):
                seen["po"] = js
        pg.on("response", on_resp)
        for slug in slugs:
            seen.clear()
            err = None
            for attempt in range(3):   # the site sometimes drops a page load (Zhejiang): try again
                try:
                    seen.clear()
                    pg.goto(f"{BASE}/query/{slug}", wait_until="networkidle", timeout=60000)
                    pg.wait_for_timeout(1000)
                    err = None
                    break
                except Exception as e:  # noqa
                    err = e
                    pg.wait_for_timeout(5000 * (attempt + 1))
            if err is not None:
                e = err
                log(f"{slug}: page failed: {type(e).__name__}")
                out["failed"].append(slug)
                continue
            rd = ((seen.get("rd") or {}).get("data") or {})
            out["regions"][slug] = {"name": rd.get("regionName"), "grid": rd.get("gridCompany"),
                                    "std": rd.get("executionStandard"), "uuid": rd.get("uuid"),
                                    "eff": rd.get("effective"), "cities": rd.get("coveredCities")}
            tree = (((seen.get("po") or {}).get("data") or {}).get("list")) or []
            combos = []
            for u in tree:
                for c in u.get("children") or []:
                    for v in c.get("children") or []:
                        combos.append((u.get("id"), c.get("id"), v.get("id")))
            got = 0
            for u, c, v in combos:
                if u in SKIP_USAGE:
                    continue
                if u not in USAGE or c not in COST or v not in VOLT:
                    out["unknown"].append([slug, u, c, v])
                    continue
                key = ("pl", u, c, v)
                if key not in seen:
                    url = f"{BASE}/query/{slug}?d={day.isoformat()}&u={USAGE[u]}&c={COST[c]}&v={VOLT[v]}"
                    try:
                        pg.goto(url, wait_until="networkidle", timeout=45000)
                        for _ in range(20):
                            if key in seen:
                                break
                            pg.wait_for_timeout(250)
                    except Exception as e:  # noqa
                        log(f"{slug} {c}-{v}: {type(e).__name__}")
                lst = (((seen.get(key) or {}).get("data") or {}).get("list")) or []
                recs = [r for r in lst if (r.get("startTime") or 0) <= ts <= (r.get("endTime") or 0)] or lst
                if not recs:
                    out["failed"].append(f"{slug} {c}-{v}")
                    continue
                if len(recs) > 1:   # e.g. Jiangsu: two records that differ only in the peak price; the page shows the first
                    log(f"{slug} {c}-{v}: {len(recs)} records for the day, keeping the first (as the page shows)")
                out["tariffs"].setdefault(slug, {})[f"{c}-{v}" if u in PLAIN else f"{u}:{c}-{v}"] = record(recs[0])
                got += 1
                pg.wait_for_timeout(400)
            if not combos:   # no option list: keep any tariff the page loaded by default
                for k, js in list(seen.items()):
                    if isinstance(k, tuple) and ((js.get("data") or {}).get("list")):
                        _, u, c, v = k
                        if u in USAGE and c in COST and v in VOLT:
                            lst = js["data"]["list"]
                            recs = [r for r in lst if (r.get("startTime") or 0) <= ts <= (r.get("endTime") or 0)] or lst
                            out["tariffs"].setdefault(slug, {})[f"{c}-{v}" if u in PLAIN else f"{u}:{c}-{v}"] = record(recs[0])
                            got += 1
                log(f"{slug}: no options; price-options said {json.dumps(seen.get('po'), ensure_ascii=False)[:400]}; "
                    f"price-list calls {[k for k in seen if isinstance(k, tuple)]}")
            log(f"{slug}: {got}/{len(combos)} tariffs ({rd.get('regionName')})")
        b.close()
    log(f"{len(out['tariffs'])} regions, {sum(len(v) for v in out['tariffs'].values())} tariffs in "
        f"{time.time() - t0:.0f}s; unknown options {out['unknown'][:10]}; failed {out['failed'][:10]}")
    return out


def merge(new, path=OUT):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data["meta"] = META
    data.setdefault("regions", {}).update({k: v for k, v in new["regions"].items() if v.get("name")})
    day = new["date"]
    ym = day[:7]
    month = data.setdefault("months", {}).setdefault(ym, {})
    for slug, combos in new["tariffs"].items():
        for ck, rec in combos.items():
            lst = month.setdefault(slug, {}).setdefault(ck, [])
            for s in lst:                       # a day is stored once: drop it from any schedule first
                if day in s["days"]:
                    s["days"].remove(day)
            lst[:] = [s for s in lst if s["days"]]
            same = next((s for s in lst if {k: s[k] for k in rec} == rec), None)
            if same:
                same["days"] = sorted(same["days"] + [day])
            else:
                lst.append(dict(rec, days=[day]))
    data.setdefault("collected", [])
    data["collected"] = sorted(set(data["collected"]) | {day})
    data["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    log(f"merged {day}: {len(new['tariffs'])} regions into {path}")


def write_fx():
    """site/data/cn_fx.json: the ECB's CNY per EUR, monthly average of the daily rates kept in apac_prices.json."""
    base = os.path.join(os.path.dirname(__file__), "..", "site", "data")
    with open(os.path.join(base, "apac_prices.json"), encoding="utf-8") as f:
        fx = json.load(f).get("fx", {})
    by = {}
    for d, r in fx.items():
        if r.get("CNY"):
            by.setdefault(d[:7], []).append(r["CNY"])
    out = {"about": "ECB euro reference rate, CNY per EUR, monthly average of working days (from apac_prices.json).",
           "months": {m: round(sum(v) / len(v), 4) for m, v in sorted(by.items())}}
    with open(os.path.join(base, "cn_fx.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    log(f"cn_fx.json: {len(out['months'])} months")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fx", action="store_true", help="write site/data/cn_fx.json from apac_prices.json")
    ap.add_argument("--date", help="day to collect (default: today in China)")
    ap.add_argument("--regions", help="comma-separated region slugs (default: all)")
    ap.add_argument("--out", help="write the day's collection here")
    ap.add_argument("--merge", help="merge a day's collection into site/data/cn_tariffs.json")
    a = ap.parse_args()
    if a.fx:
        write_fx()
        return
    if a.merge:
        with open(a.merge, encoding="utf-8") as f:
            merge(json.load(f))
        return
    day = datetime.strptime(a.date, "%Y-%m-%d").date() if a.date else datetime.now(CST).date()
    new = collect(day, set(a.regions.split(",")) if a.regions else None)
    if not new["tariffs"]:
        sys.exit("no tariffs collected")
    with open(a.out or "/tmp/cn_day.json", "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False)


if __name__ == "__main__":
    main()

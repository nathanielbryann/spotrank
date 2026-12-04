"""JKM LNG price for the Asia-Pacific Market data: site/data/apac_fuel.json.

Source: ICE Futures Europe, JKM LNG (Platts) Future (product 6753280; the price chart behind its product page),
daily settlements in USD/MMBtu. Each day stores the first contract ICE lists on that day (the front month), with
its contract month, so the series rolls the way a front-month chart does. ICE only serves recent history for
contracts that are still trading, so the automatic series starts when this script first ran; older days can come
from a manual file, data/jkm_manual.csv (columns date,usd_mmbtu), which always wins. The manual file now holds
Investing.com's JKMc1 history (CME), 4 Jan 2021 to 3 Dec 2026: the nearest contract, including the month in its
pricing period, which ICE's public chart doesn't list; so the two sources differ by a contract month at the join.
Euro: the ECB euro reference rate (USD per EUR), the latest on or before the day; 1 MMBtu = 0.293071 MWh.

    python scripts/fetch_jkm.py
"""
import csv
import io
import json
import os
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "apac_fuel.json")
MANUAL = os.path.join(HERE, "..", "data", "jkm_manual.csv")
ICE = "https://www.ice.com/marketdata/api/productguide/charting"
PRODUCT, HUB = 4172, 7903
ECB = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MON = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
MAX_MOVE = 0.35
# where data/jkm_manual.csv comes from (shown on the page)
MANUAL_SOURCE = ("Investing.com, LNG Japan/Korea Marker (Platts) Futures historical data (JKMc1, CME: the nearest contract, "
                 "including the month in its pricing period), downloaded 3 Dec 2026")


def get(url):
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/csv,*/*",
                                                       "Referer": "https://www.ice.com/products/6753280/JKM-LNG-PLATTS-Future/data"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(3 * (i + 1))
    raise last


def strip_key(s):
    m = re.fullmatch(r"([A-Z][a-z]{2})(\d{2})", s or "")
    return (2000 + int(m.group(2)), MON[m.group(1)]) if m else None


def load():
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def main():
    ds = load()
    jkm = ds.get("jkm", {}).get("days", {})   # date -> [usd_mmbtu, contract, source]
    notes = []
    try:
        contracts = []
        for mode in (2, 1):
            try:
                for c in json.loads(get(f"{ICE}/contract-data?productId={PRODUCT}&hubId={HUB}&mode={mode}")):
                    if strip_key(c.get("marketStrip")) and all(c["marketId"] != x["marketId"] for x in contracts):
                        contracts.append(c)
            except Exception as e:  # noqa
                notes.append(f"contract list mode {mode}: {e}")
        if not contracts:
            raise RuntimeError("ICE listed no JKM contracts")
        contracts.sort(key=lambda c: strip_key(c["marketStrip"]))
        front = contracts[0]
        bars = json.loads(get(f"{ICE}/data/historical?marketId={front['marketId']}&historicalSpan=1")).get("bars") or []
        hist = {datetime.strptime(b[0], "%a %b %d %H:%M:%S %Y").date().isoformat(): float(b[1]) for b in bars if b[1] is not None}
        # keep the front contract's recent settlements: the last two weeks on the first run, then whatever is new
        cutoff = (date.today() - timedelta(days=14)).isoformat()
        strip = front["marketStrip"]
        # after a roll (ICE's first listed contract changes around the 16th, when the old one enters its pricing
        # period) the new contract only adds days after the last stored day: a stored day keeps the contract that
        # was the nearest one on that day
        latest = max((x for x in jkm if jkm[x][2] == "a"), default=None)
        rolled = latest is not None and jkm[latest][1] != strip
        added = 0
        prev = None
        for d in sorted(hist):
            if d < cutoff:
                continue
            if d in jkm and jkm[d][2] == "a" and jkm[d][1] != strip:
                continue
            if rolled and d <= latest and d not in jkm:
                continue
            v = hist[d]
            last = [jkm[x][0] for x in sorted(jkm) if x < d]
            ref = last[-1] if last else prev
            if ref and abs(v / ref - 1) > MAX_MOVE:
                notes.append(f"{d}: {v} skipped, {abs(v / ref - 1):.0%} away from the day before")
                continue
            if d not in jkm or jkm[d][2] == "a":
                if d not in jkm or jkm[d][:2] != [v, strip]:
                    added += 1
                jkm[d] = [v, strip, "a"]
            prev = v
        notes.append(f"ICE front contract {front['marketStrip']} (marketId {front['marketId']}): {len(hist)} settlements, {added} new or updated")
    except Exception as e:  # noqa
        notes.append(f"ICE failed: {type(e).__name__}: {e}; JKM left as it was")
    # manual values always win
    if os.path.exists(MANUAL):
        n = 0
        with open(MANUAL, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                try:
                    d = date.fromisoformat(r["date"].strip()).isoformat()
                    jkm[d] = [float(r["usd_mmbtu"]), "", "m"]
                    n += 1
                except (KeyError, ValueError):
                    continue
        notes.append(f"manual file: {n} days")
        # inside the manual history, ICE-only days (e.g. US holidays, when CME is shut) would mix two contract months: drop them
        last_m = max((d for d in jkm if jkm[d][2] == "m"), default=None)
        drop = [d for d in jkm if last_m and jkm[d][2] == "a" and d <= last_m]
        for d in drop:
            del jkm[d]
        if drop:
            notes.append(f"dropped {len(drop)} ICE day(s) inside the manual history: {', '.join(drop[:5])}")
    usd = ds.get("usd", {})
    try:
        since = min(jkm) if jkm else (date.today() - timedelta(days=30)).isoformat()
        txt = get(f"{ECB}?startPeriod={since}&format=csvdata").decode("utf-8")
        for r in csv.DictReader(io.StringIO(txt)):
            try:
                usd[r["TIME_PERIOD"]] = float(r["OBS_VALUE"])
            except (KeyError, ValueError):
                pass
    except Exception as e:  # noqa
        notes.append(f"ECB failed: {e}")
    out = {"about": ("JKM LNG futures settlements, USD/MMBtu: source m = the manual file (see manual_source), a = ICE Futures Europe, "
                     "JKM LNG (Platts) Future, first listed contract, with its contract month. usd: ECB reference rate, USD per EUR. "
                     "Built by scripts/fetch_jkm.py."),
           "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
           "jkm": {"name": "JKM LNG front month", "unit": "USD/MMBtu", "mwh_per_mmbtu": 0.293071,
                   "source": "ICE Futures Europe, JKM LNG (Platts) Future, daily settlement of the first listed contract",
                   "url": "https://www.ice.com/products/6753280/JKM-LNG-PLATTS-Future/data",
                   "manual_source": MANUAL_SOURCE if os.path.exists(MANUAL) else None, "days": dict(sorted(jkm.items()))},
           "usd": dict(sorted(usd.items()))}
    out.update({k: v for k, v in ds.items() if k not in out})   # other keys (Newcastle coal, World Bank: scripts/fetch_newc.py) stay
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    for n in notes:
        print(n)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### JKM\n\n" + "\n".join(f"- {n}" for n in notes) + "\n")


if __name__ == "__main__":
    main()

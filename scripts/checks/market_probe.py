"""One-off probe: IEX area prices / RTM / GDAM pages, and candidate sources for more Chinese provinces."""
import json, re, sys, time, urllib.request, gzip
from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
IEX = [
    "https://www.iexindia.com/market-data/day-ahead-market/area-prices",
    "https://www.iexindia.com/market-data/real-time-market/market-snapshot",
    "https://www.iexindia.com/market-data/real-time-market/area-prices",
    "https://www.iexindia.com/market-data/green-day-ahead-market/market-snapshot",
]

def iex():
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000})
        for url in IEX:
            pg = ctx.new_page()
            api = []
            def on_resp(r):
                try:
                    if "json" in (r.headers.get("content-type") or ""):
                        api.append((r.request.method, r.url, r.status, r.text()[:300]))
                except Exception:
                    pass
            pg.on("response", on_resp)
            print(f"\n### {url}")
            try:
                pg.goto(url, wait_until="networkidle", timeout=90000)
                pg.wait_for_timeout(3000)
                print("title:", pg.title())
                sels = pg.locator(".MuiSelect-select")
                print("selects:", [s.strip() for s in sels.all_inner_texts()])
                try:
                    sels.nth(1).click(); pg.wait_for_timeout(500)
                    print("period options:", pg.get_by_role("option").all_inner_texts())
                    pg.get_by_role("option", name="Yesterday", exact=True).click()
                    pg.get_by_text("Update Report", exact=True).first.click()
                    pg.wait_for_load_state("networkidle", timeout=60000); pg.wait_for_timeout(2500)
                except Exception as e:
                    print("choose failed:", type(e).__name__, str(e)[:150])
                for t, tb in enumerate(pg.locator("table").all()[:3]):
                    hd = [h.strip() for h in tb.locator("thead th").all_inner_texts()]
                    rows = tb.locator("tbody tr").all()
                    print(f"table {t}: {len(rows)} rows; head {hd}")
                    for tr in rows[:3]:
                        print("   ", [c.strip() for c in tr.locator("td").all_inner_texts()])
            except Exception as e:
                print("FAILED", type(e).__name__, str(e)[:200])
            seen = set()
            for m, u, s, t in api:
                k = u.split("?")[0]
                if k in seen: continue
                seen.add(k)
                print(f"  json {m} {s} {u[:200]}\n     {t[:200]!r}")
            pg.close()
        b.close()

CN = [
    "https://mevr.com.cn/", "https://mevr.com.cn/sx/", "https://mevr.com.cn/sd/", "https://mevr.com.cn/gs/",
    "https://mevr.com.cn/zj/", "https://mevr.com.cn/ah/", "https://mevr.com.cn/hb/", "https://mevr.com.cn/nm/",
    "https://mevr.com.cn/mx/", "https://mevr.com.cn/sc/", "https://mevr.com.cn/js/", "https://mevr.com.cn/gx/",
    "https://mevr.com.cn/yn/", "https://mevr.com.cn/hn/", "https://mevr.com.cn/gz/",
]

def cn():
    print("\n## China candidates")
    for u in CN:
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "gzip"}), timeout=40)
            body = r.read()
            if r.headers.get("Content-Encoding") == "gzip": body = gzip.decompress(body)
            txt = body.decode("utf-8", "replace")
            title = re.search(r"<title>(.*?)</title>", txt, re.S)
            hrefs = sorted(set(re.findall(r'href=["\']([^"\'#]+)["\']', txt)))[:60]
            print(f"- {u}: {r.status} {len(body)} B title={title.group(1).strip()[:80] if title else None}")
            if u.endswith(".cn/"):
                print("  links:", hrefs)
            m = re.findall(r"[\u4e00-\u9fff]{2,}(?:现货|电价|均价)[\u4e00-\u9fff]{0,6}", txt)
            if m: print("  words:", sorted(set(m))[:15])
        except Exception as e:
            print(f"- {u}: FAILED {type(e).__name__} {str(e)[:120]}")

if __name__ == "__main__":
    cn()
    iex()

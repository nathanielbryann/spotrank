"""One-off probe: where IEX's area prices live, and what the pages show."""
import re
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PAGES = ["https://www.iexindia.com/market-data/day-ahead-market/market-snapshot",
         "https://www.iexindia.com/market-data/day-ahead-market/area-prices",
         "https://www.iexindia.com/market-data/high-price-day-ahead-market/area-prices",
         "https://www.iexindia.com/market-data/real-time-market/area-prices"]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000})
    for i, url in enumerate(PAGES):
        pg = ctx.new_page()
        print(f"\n### {url}")
        try:
            r = pg.goto(url, wait_until="networkidle", timeout=90000)
            print("status", r.status if r else None, "final", pg.url)
            pg.wait_for_timeout(8000)
            if i == 0:
                hrefs = sorted(set(pg.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")))
                print("market-data links:", [h for h in hrefs if "market-data" in h])
            txt = re.sub(r"\s+", " ", pg.inner_text("body"))
            print("text:", txt[:1500])
            print("selects:", pg.locator(".MuiSelect-select").all_inner_texts(), "| tables:", pg.locator("table").count())
            for tb in pg.locator("table").all()[:2]:
                print("  head", [h.strip() for h in tb.locator("thead th").all_inner_texts()][:20])
                for tr in tb.locator("tbody tr").all()[:2]:
                    print("   ", [c.strip() for c in tr.locator("td").all_inner_texts()][:20])
        except Exception as e:
            print("FAILED", type(e).__name__, str(e)[:200])
        pg.close()
    b.close()

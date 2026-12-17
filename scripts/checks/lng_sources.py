"""Check: GACC English statistics pages, following the monthly tables to the natural gas / LNG lines."""
import re
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
base = "http://english.customs.gov.cn"


def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": base + "/"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def absu(u):
    return u if u.startswith("http") else base + ("" if u.startswith("/") else "/") + u


seen = set()
for cid in (1, 2):
    u = f"{base}/Statistics/Statistics?ColumnId={cid}"
    try:
        h = get(u)
    except Exception as e:  # noqa
        print(cid, "failed", type(e).__name__, str(e)[:80]); continue
    links = [(absu(a), re.sub(r"\s+", " ", n).strip()) for a, n in re.findall(r'href="([^"]+)"[^>]*>([^<]{4,160})<', h)]
    items = [(a, n) for a, n in links if re.search(r"(?i)statistics/statistics\?|/Statistics/.+\.html|Detail|dataDetail|\.xls|2026", a + n)]
    print(f"ColumnId={cid}: {re.findall(r'<title>(.*?)</title>', h, re.S)[:1]} {len(links)} links; e.g.", [n[:70] for a, n in items[:12]])
    for a, n in items:
        if re.search(r"(?i)major imports", n) and a not in seen and len(seen) < 4:
            seen.add(a)
            try:
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", get(a)))
            except Exception as e:  # noqa
                print("   ", n[:70], "failed", type(e).__name__); continue
            i = t.lower().find("natural gas")
            print("   ->", n[:90], a)
            print("      ", t[max(0, i - 150):i + 450] if i >= 0 else "no 'natural gas' on the page; text: " + t[:300])
            j = t.lower().find("liquefied")
            print("       liquefied:", t[max(0, j - 100):j + 250] if j >= 0 else "none")

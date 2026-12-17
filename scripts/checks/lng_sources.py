"""Check: where the monthly LNG import figures sit on GACC's English site and in Japan's monthly release."""
import re
import subprocess
import tempfile
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(u, ref=None):
    req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": ref or u})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def text(b):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))


base = "http://english.customs.gov.cn"
h = get(base + "/statics/report/monthly.html").decode("utf-8", "replace")
links = re.findall(r'href="([^"]+)"[^>]*>\s*([^<]{3,120})<', h)
print("GACC monthly bulletin links:")
for u, n in links:
    if re.search(r"(?i)major|commod|import|2026|table|\(\d+\)", n):
        print("  ", n.strip()[:100], "|", u)
cand = [(u, n) for u, n in links if re.search(r"(?i)major.*import|import.*major|imports of major", n)]
for u, n in cand[:3]:
    full = u if u.startswith("http") else base + ("" if u.startswith("/") else "/") + u
    try:
        t = text(get(full, base))
        i = t.lower().find("natural gas")
        j = t.lower().find("liquefied")
        print("\n==", n.strip()[:80], full)
        print("  natural gas:", t[max(0, i - 200):i + 400] if i >= 0 else "none")
        print("  liquefied:", t[max(0, j - 200):j + 300] if j >= 0 else "none")
    except Exception as e:  # noqa
        print("  failed", full, type(e).__name__, str(e)[:100])

# Japan: the monthly release's LNG line
b = get("https://www.customs.go.jp/toukei/shinbun/trade-st_e/2026/2026114e.pdf")
with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
    f.write(b)
    f.flush()
    t = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
print("\nJapan Nov 2026 provisional, LNG lines:")
for l in t.splitlines():
    if "LNG" in l:
        print("  ", l.strip()[:160])
# Japan: the 10-day and 20-day releases, do they have commodities?
h = get("https://www.customs.go.jp/toukei/shinbun/happyou_e.htm").decode("utf-8", "replace")
print("\nJapan release links (first 25):")
for u, n in re.findall(r'href="([^"]+)"[^>]*>\s*([^<]{2,40})<', h)[:400]:
    if re.search(r"trade-st_e/2026/2026(11|12)", u):
        print("  ", n.strip(), u)

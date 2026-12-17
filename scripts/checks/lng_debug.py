import os, re, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import fetch_lng_imports as F
for y, m in ((2016, 1), (2017, 6), (2019, 5), (2021, 3), (2023, 8), (2024, 12)):
    for kind in "6457":
        u = f"https://www.customs.go.jp/toukei/shinbun/trade-st_e/{y}/{y}{m:02d}{kind}e.pdf"
        try:
            b = F.get(u, tries=1)
            t = F.pdf_text(b)
            l = [x.strip()[:120] for x in t.splitlines() if "LNG" in x][:2]
            print(y, m, kind, "OK", len(b), t[:150].replace("\n", " ")[:150], l)
        except Exception as e:
            print(y, m, kind, type(e).__name__, getattr(e, "code", ""))
h = F.get("https://www.customs.go.jp/toukei/shinbun/happyou_e.htm?os=i").decode("utf-8", "replace")
print("archive links:", re.findall(r'href="([^"]*trade-st_e/20(?:1[6-9]|2[0-3])[^"]*\.pdf)"', h)[:30])
base = "http://english.customs.gov.cn"
h = F.get(base + "/Statistics/Statistics?ColumnId=1", ref=base + "/").decode("utf-8", "replace")
for a, n in re.findall(r'href="([^"]+)"[^>]*>([^<]{4,160})<', h):
    if "Major Imports" in n:
        print("CN:", repr(n[:150]), a)

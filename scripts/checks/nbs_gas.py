import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import fetch_lng_imports as F
lst = "https://www.stats.gov.cn/english/PressRelease/"
t = F.get(lst, ref=lst).decode("utf-8", "replace")
items = re.findall(r'href="([^"]+)"[^>]*>([^<]*Energy Production[^<]*)<', t)
print(items[:3])
for h, title in items[:2] + [("https://www.stats.gov.cn/english/PressRelease/202311/t20231128_1944961.html", "Oct 2023")]:
    b = F.get(h if h.startswith("http") else lst + h.lstrip("./"), ref=lst).decode("utf-8", "replace")
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.replace("&nbsp;", " ")))
    print("\n==", title)
    for m in re.finditer(r"(?i)natural gas", x):
        print("  ..", x[max(0, m.start() - 200):m.start() + 200])

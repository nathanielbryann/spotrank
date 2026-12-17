import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import fetch_lng_imports as F
lst = "https://www.stats.gov.cn/english/PressRelease/"
for i in (0, 1, 2, 10, 20):
    t = F.get(lst + ("index.html" if i == 0 else f"index_{i}.html"), ref=lst).decode("utf-8", "replace")
    x = re.sub(r"\s+", " ", t)
    print(i, [x[max(0, m.start() - 160):m.start() + 80] for m in re.finditer(r"(?i)energy", x)][:4])

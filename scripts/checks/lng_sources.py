"""Check: China customs table (6) Major Imports (gas lines); JODI Gas latest months for CN, JP, KR."""
import io
import re
import urllib.request
import zipfile

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(u, ref=None):
    req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": ref or u})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


for u in ("http://english.customs.gov.cn/Statics/7ae9a2c5-d911-41d7-bf39-42f77f009854.html",):
    h = get(u, "http://english.customs.gov.cn/").decode("utf-8", "replace")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S)
    print("China table (6), Nov 2026, rows:", len(rows))
    for r in rows:
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).replace("&nbsp;", " ").strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        line = " | ".join(cells)
        if re.search(r"(?i)gas|unit|commodit|crude|coal|liquef", line):
            print("  ", line[:220])

b = get("https://www.jodidata.org/jodi-publisher/gas/31/GAS_world_NewFormat.zip")
z = zipfile.ZipFile(io.BytesIO(b))
print("files:", [(i.filename, i.file_size) for i in z.infolist()])
lines = z.read(z.infolist()[0].filename).decode("utf-8", "replace").splitlines()
print("header:", lines[0])
print("\nJODI Gas: LNG imports (IMPLNG), last 4 months per country, and first month")
for c in ("CN", "JP", "KR"):
    rows = [l.split(",") for l in lines if l.startswith(c + ",") and ",IMPLNG," in l]
    months = sorted({r[1] for r in rows})
    print(f"  {c}: {months[0]} to {months[-1]} ({len(months)} months); units {sorted({r[4] for r in rows})}")
    for m in months[-4:]:
        print("     ", m, [(r[4], r[5], r[6]) for r in rows if r[1] == m])
print("  flows for JP:", sorted({l.split(',')[3] for l in lines if l.startswith('JP,')}))

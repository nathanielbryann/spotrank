"""Check: China customs English tables (major imports), and LNG import sources for South Korea without a data.go.kr key."""
import io
import re
import urllib.request
import zipfile

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(u, ref=None, data=None, headers=None):
    h = {"User-Agent": UA, "Referer": ref or u}
    h.update(headers or {})
    req = urllib.request.Request(u, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.status, r.headers.get("content-type", ""), r.read()


def txt(b):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))


def section(t):
    print("\n## " + t)


section("GACC English: every table listed on the statistics pages")
base = "http://english.customs.gov.cn"
for u in (base + "/Statistics/Statistics?ColumnId=1", base + "/Statistics/Statistics?ColumnId=1&page=2", base + "/statics/report/preliminary.html"):
    try:
        _, _, b = get(u, base + "/")
        h = b.decode("utf-8", "replace")
        for a, n in re.findall(r'href="([^"]+)"[^>]*>([^<]{4,160})<', h):
            n = re.sub(r"\s+", " ", n).replace("&#39;", "'").replace("&amp;", "&").strip()
            if re.search(r"^\W*[(（]\d+[)）]|Import|Export", n):
                print("  ", n[:100], "|", a)
    except Exception as e:  # noqa
        print("  ", u, "failed", type(e).__name__, str(e)[:80])
# follow any "Major Imports" table
try:
    _, _, b = get(base + "/Statistics/Statistics?ColumnId=1", base + "/")
    h = b.decode("utf-8", "replace")
    for a, n in re.findall(r'href="([^"]+)"[^>]*>([^<]{4,160})<', h):
        if re.search(r"(?i)major\s+imports", n):
            full = a if a.startswith("http") else base + a
            _, _, b2 = get(full, base + "/")
            t = txt(b2)
            i = t.lower().find("natural gas")
            print("\n  ->", n.strip()[:90], full)
            print("    ", t[max(0, i - 100):i + 600] if i >= 0 else "no natural gas; " + t[400:900])
            break
except Exception as e:  # noqa
    print("  follow failed", type(e).__name__, str(e)[:100])

section("JODI Gas World Database (free CSV): LNG imports for China, Japan, Korea")
for u in ("https://www.jodidata.org/gas/database/data-downloads.aspx",
          "https://www.jodidata.org/_resources/files/downloads/gas-data/jodi_gas_csv_beta.zip"):
    try:
        st, ct, b = get(u)
        print(f"  {u}: HTTP {st} {ct[:40]} {len(b)} B")
        if b[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(b))
            print("   files:", [(i.filename, i.file_size) for i in z.infolist()])
            name = z.infolist()[0].filename
            lines = z.read(name).decode("utf-8", "replace").splitlines()
            print("   header:", lines[0][:300])
            for l in lines:
                if re.match(r'"?(CN|JP|KR)"?,', l) and "LNG" in l.upper() and ("IMP" in l.upper()):
                    pass
            hits = [l for l in lines if re.search(r'^"?(KR|JP|CN)\b', l) and re.search(r"(?i)LNG", l)]
            print("   KR/JP/CN LNG rows:", len(hits))
            for l in hits[-12:]:
                print("    ", l[:200])
        else:
            t = txt(b)
            print("   ", [x for x in re.findall(r'href="([^"]+\.(?:zip|csv))"', b.decode("utf-8", "replace"))][:10], t[:300])
    except Exception as e:  # noqa
        print(f"  {u}: {type(e).__name__} {str(e)[:100]}")

section("Korea: KESIS (Korea Energy Statistics Information System)")
for u in ("https://www.kesis.net/", "https://www.kesis.net/sub/sub_0003.jsp", "https://kosis.kr/statHtml/statHtml.do?orgId=337&tblId=DT_337N_A010"):
    try:
        st, ct, b = get(u)
        print(f"  {u}: HTTP {st} {ct[:30]} {len(b)} B | {txt(b)[:300]}")
    except Exception as e:  # noqa
        print(f"  {u}: {type(e).__name__} {str(e)[:100]}")

section("Korea: customs trade statistics site, the endpoints its pages call")
try:
    st, ct, b = get("https://tradedata.go.kr/cts/index.do")
    h = b.decode("utf-8", "replace")
    js = sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', h)))
    print("  scripts:", js[:20])
    eps = set(re.findall(r'["\'](/cts/[A-Za-z0-9_/]+\.do)["\']', h))
    for j in js[:15]:
        try:
            _, _, jb = get(j if j.startswith("http") else "https://tradedata.go.kr" + j)
            eps |= set(re.findall(r'["\'](/cts/[A-Za-z0-9_/]+\.do)["\']', jb.decode("utf-8", "replace")))
        except Exception:  # noqa
            pass
    print("  endpoints:", sorted(eps)[:60])
    links = sorted(set(re.findall(r'href="(/cts/[^"]+)"[^>]*>\s*([^<]{2,40})<', h)))
    print("  menu:", links[:60])
except Exception as e:  # noqa
    print("  failed", type(e).__name__, str(e)[:100])

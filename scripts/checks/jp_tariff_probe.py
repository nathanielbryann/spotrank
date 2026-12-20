"""One-off probe: TEPCO EP high-voltage standard menu sources, full text of the PDFs."""
import re, subprocess, sys, tempfile, urllib.request, gzip
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "gzip"}), timeout=60)
    b = r.read()
    if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
    return r.status, b
def pdftext(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b); f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
for u, n in [(a.split()[0], int(a.split()[1]) if len(a.split()) > 1 else 6000) for a in sys.argv[1:]]:
    print(f"\n######## {u}")
    try:
        s, b = get(u)
        if b[:4] == b"%PDF":
            t = pdftext(b); print(f"status {s}, PDF {len(b)} B, {len(t)} chars"); print(t[:n])
        else:
            t = b.decode("utf-8", "replace")
            links = sorted(set(re.findall(r'href="([^"]+)"', t)))
            print(f"status {s}, HTML {len(b)} B"); print("\n".join(l for l in links if re.search(r"pdf|backnumber|adjust", l))[:n])
    except Exception as e:
        print("FAILED", type(e).__name__, str(e)[:200])

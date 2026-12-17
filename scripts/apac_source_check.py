"""Source check for the Asia-Pacific pages: can a GitHub runner reach a source, and what does it send back?
Changes nothing on the site.

Push .github/apac-check.txt to run it (workflow "APAC source check"):

    urls
    # 1200                                   <- any line starting with #: ignored (change it to re-run)
    https://example.org/page.html
    https://example.org/data.csv  https://example.org/      <- optional second field: the Referer

Each URL is fetched once; the report (diagnostics/apac/source_check.md, committed) gives the status, content type,
size and a look at the content (title and text for HTML, the first lines for CSV/text, the text of a PDF's first
page, the file list of a zip). The files themselves go to diagnostics/apac/files/, which the workflow uploads as a
run artifact ("apac-source-check", kept 14 days: gh run download <run id> -n apac-source-check) and does not commit.

Or, to try out code that needs the network (a parser against the live files, say):

    script
    # 1200
    scripts/some_check.py --any args       <- run from the repository root; its output goes into the report

The probes written for each source while building the pages (JEPX, AEMO, EMC, IEX, KPX, Single Buyer, IEMOP, CEA,
NBS, energydc ...) are in the git history of this file, up to December 2026.
"""
import gzip
import html
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "diagnostics", "apac")
FILES = os.path.join(OUT, "files")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
JAR = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(JAR))
REPORT = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    REPORT.append(s)


def get(url, data=None, headers=None, timeout=60):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en,ja;q=0.8", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=h)
    t = time.time()
    with OPENER.open(req, timeout=timeout) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return r.status, dict(r.headers), body, time.time() - t


def save(name, body):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(body)


def section(title):
    log("")
    log("## " + title)


def attempt(label, fn):
    try:
        fn()
    except Exception as e:  # noqa
        log(f"- {label}: FAILED {type(e).__name__}: {str(e)[:300]}")
        if isinstance(e, urllib.error.HTTPError):
            try:
                body = e.read()[:600]
                log("  body: " + body.decode("utf-8", "replace").replace("\n", " ")[:600])
            except Exception:
                pass


def links(body, pat):
    txt = body.decode("utf-8", "replace")
    found = set(re.findall(r'(?:href|src|action|data-[a-z-]+)=["\']([^"\']+)["\']', txt))
    return sorted(x for x in found if re.search(pat, x, re.I))


def head_text(body, n=6, enc="utf-8"):
    lines = body.decode(enc, "replace").splitlines()
    return lines[:n]


def look(name, ctype, body):
    """A short description of what came back."""
    if body[:4] == b"%PDF":
        import subprocess
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(body)
            f.flush()
            try:
                t = subprocess.run(["pdftotext", "-l", "1", "-layout", f.name, "-"], capture_output=True, text=True, timeout=60).stdout
            except Exception as e:  # noqa
                t = f"(pdftotext: {type(e).__name__})"
        return "PDF, page 1: " + re.sub(r"\s+", " ", t)[:800]
    if body[:2] == b"PK":
        try:
            z = zipfile.ZipFile(io.BytesIO(body))
            return "zip: " + ", ".join(f"{i.filename} ({i.file_size} B)" for i in z.infolist()[:20])
        except Exception as e:  # noqa
            return f"zip, unreadable ({type(e).__name__})"
    txt = body.decode("utf-8", "replace")
    if "html" in ctype or txt.lstrip()[:15].lower().startswith(("<!doctype", "<html")):
        title = re.findall(r"<title[^>]*>(.*?)</title>", txt, re.S | re.I)
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", txt)))
        return f"HTML, title {html.unescape(title[0].strip())[:120] if title else '-'!r}: {html.unescape(text)[:800]}"
    return "first lines: " + " | ".join(txt.splitlines()[:8])[:800]


def urls(lines):
    os.makedirs(FILES, exist_ok=True)
    for i, line in enumerate(lines, 1):
        parts = line.split()
        u, ref = parts[0], (parts[1] if len(parts) > 1 else None)
        name = f"{i:02d}_" + re.sub(r"[^A-Za-z0-9._-]+", "_", urllib.parse.urlparse(u).path.rsplit("/", 1)[-1] or "index")[:60]

        def one():
            st, hd, body, dt = get(u, headers={"Referer": ref} if ref else None, timeout=90)
            ct = hd.get("Content-Type", "")
            with open(os.path.join(FILES, name), "wb") as f:
                f.write(body)
            log(f"- {u}: HTTP {st}, {ct[:40]}, {len(body)} B, {dt:.1f} s -> files/{name}")
            log("  " + look(name, ct, body))
        attempt(u, one)


def main():
    log(f"# APAC source check {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", ".github", "apac-check.txt")
    lines = [l.strip() for l in open(path, encoding="utf-8").read().splitlines()]
    mode, rest = (lines[0] if lines else ""), [l for l in lines[1:] if l and not l.startswith("#")]
    if mode == "urls":
        urls(rest)
    elif mode == "script" and rest:
        import shlex
        import subprocess
        args = shlex.split(rest[0])
        log(f"$ python {' '.join(args)}")
        r = subprocess.run([sys.executable] + args, capture_output=True, text=True, timeout=1500, cwd=os.path.join(HERE, ".."))
        log("```")
        log((r.stdout + ("\n" + r.stderr if r.stderr else ""))[-60000:])
        log("```")
        log(f"exit code {r.returncode}")
    else:
        log(f"Unknown mode {mode!r}: the first line of .github/apac-check.txt should be 'urls' or 'script' (see the top of this script).")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "source_check.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(REPORT) + "\n")


if __name__ == "__main__":
    main()

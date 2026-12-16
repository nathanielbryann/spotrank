"""Asia-Pacific Spot Price Daily: one issue per delivery day, the sister of the European Spot Price Daily.

Built from site/data/apac_prices.json (scripts/fetch_apac.py) and site/data/apac-map.json (scripts/build_apac_map.py).
An issue covers yesterday's delivery day (Helsinki date minus one): every market's own local day is complete by
then, including the real-time markets (Australia, New Zealand, Singapore). Japan's day-ahead auction has already
cleared today and tomorrow too; the issue shows those in a box. Findings are rule-based: fixed sentence patterns
filled with the day's numbers, so every sentence can be checked against the data.

    python scripts/build_apac_issue.py                        # yesterday (Helsinki)
    python scripts/build_apac_issue.py --date 2026-12-02 --pdf
    python scripts/build_apac_issue.py --pdf --skip-if-done   # the daily run: build once, again only if more zones arrive

Writes site/apac/<date>/index.html, issue.json and, with --pdf, asia-pacific-spot-price-daily-<date>.pdf;
then rewrites the archive page site/apac/index.html.
"""
import argparse
import html
import json
import os
import re
import shutil
import statistics as st
import subprocess
import tempfile
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from build_daily_issue import MONS, MONTHS, WDAYS, colour_scale, dates_between, eur, ink_for, join_and, nice_day

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "site")
DATA = os.path.join(SITE, "data")
SITE_URL = "https://nathanielbryann.github.io/spotrank/"
PARTIAL = 0.9
SYM = {"JPY": "¥", "AUD": "A$", "NZD": "NZ$", "SGD": "S$", "INR": "₹", "CNY": "CN¥", "KRW": "₩", "MYR": "RM", "PHP": "₱"}
NEM = ["AU-QLD", "AU-NSW", "AU-VIC", "AU-SA", "AU-TAS"]
JP_AREAS = ["JP-HKD", "JP-THK", "JP-TKY", "JP-CHB", "JP-HKR", "JP-KNS", "JP-CGK", "JP-SKK", "JP-KYS"]
COUNTRY = {"JP": "Japan", "AU": "Australia", "NZ": "New Zealand", "SG": "Singapore", "IN": "India", "CN": "China", "KR": "South Korea", "MY": "Malaysia", "PH": "Philippines"}
IEX_CAP = 10000   # INR/MWh, the day-ahead price ceiling

# composite map: where each panel goes on the canvas (x, y, scale), and label positions in panel units
# Singapore sits above Australia and New Zealand, as on a globe; Japan is on the left
CANVAS = (1270, 640)
PLACE = {"JP": (0, 20, 0.955), "AU": (600, 192, 0.86), "NZ": (1120, 420, 0.44), "SG": (640, 28, 0.72)}
INSETS = {"NZ": "NEW ZEALAND", "SG": "SINGAPORE"}   # drawn at their own scale, in a dashed frame
LABEL_AT = {   # panel units; a label away from its zone gets a thin leader line to the zone's centre
    "JP-HKR": (232, 352), "JP-KNS": (250, 535), "JP-SKK": (175, 590), "JP-CGK": (165, 412),
    "JP-KYS": (62, 572), "JP-CHB": (330, 486), "JP-TKY": (450, 425),
    "AU-TAS": (506, 455), "AU-VIC": (395, 425), "AU-SA": (325, 260), "AU-NSW": (478, 330),
    "NZ-NI": (252, 140), "NZ-SI": (60, 300),
}
# market boxes, canvas units: (x, y, horizontal anchor, vertical anchor). Boxes are sized in em (the page scales
# their font to the screen), so a box at the canvas edge is anchored by that edge and can never be cut off.
BOX_AT = {"JP": (167, 244, "center", "center"), "AU": (1262, 8, "right", "top"),
          "NZ": (1262, 236, "right", "top"), "SG": (872, 99, "left", "center")}


# ---------------------------------------------------------------- data
def load_json(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


class Data:
    def __init__(self):
        ds = load_json("apac_prices.json")
        self.zones = [z["id"] for z in ds["zones"]]
        self.meta = {z["id"]: z for z in ds["zones"]}
        self.markets = ds["markets"]
        self.status = ds.get("status", {})
        self.extra = ds.get("extra", {})
        self.L, self.LO, self.HI, self.NEG = {}, {}, {}, {}
        for d, rec in ds["days"].items():
            for i, z in enumerate(self.zones):
                if rec["a"][i] is None:
                    continue
                self.L.setdefault(d, {})[z] = rec["a"][i]
                self.LO.setdefault(d, {})[z] = rec["lo"][i]
                self.HI.setdefault(d, {})[z] = rec["hi"][i]
                self.NEG.setdefault(d, {})[z] = rec["neg"][i]
        self.fx = ds.get("fx", {})
        self.fx_days = sorted(self.fx)
        self.nz_all = {d: e["NZ_all"] for d, e in self.extra.items() if "NZ_all" in e}   # NZD/MWh, every node

    def rate(self, ccy, d):
        """ECB rate (ccy per EUR): the latest on or before d (before the first one, the first one)."""
        best = None
        for x in self.fx_days:
            if x > d and best is not None:
                break
            if ccy in self.fx[x]:
                best = (x, self.fx[x][ccy])
                if x > d:
                    break
        return best

    def to_eur(self, z, v, at):
        """Local value v of zone z in EUR/MWh at the ECB rate of day `at`."""
        m = self.meta[z]
        r = self.rate(m["ccy"], at)[1]
        return v * (1000 if m["unit"] == "JPY/kWh" else 1) / r

    def eur_day(self, d, at=None):
        return {z: self.to_eur(z, v, at or d) for z, v in self.L.get(d, {}).items()}

    def nz_avg(self, a, b, at):
        """New Zealand's all-node average over a..b: (EUR at the rate of `at`, NZD, partial) or None."""
        days = dates_between(a, b)
        vals = [self.nz_all[d] for d in days if d in self.nz_all]
        if not vals:
            return None
        lv = sum(vals) / len(vals)
        return (lv / self.rate("NZD", at)[1], lv, len(vals) < PARTIAL * len(days))

    def period(self, a, b, at):
        """{zone: (avg EUR at the rate of `at`, avg local, n days, partial)} over a..b."""
        days = dates_between(a, b)
        out = {}
        for z in self.zones:
            vals = [self.L[d][z] for d in days if d in self.L and z in self.L[d]]
            if vals:
                lv = sum(vals) / len(vals)
                out[z] = (self.to_eur(z, lv, at), lv, len(vals), len(vals) < PARTIAL * len(days))
        return out


D_ = None   # the Data, set by build()


def name(z):
    return D_.meta[z]["name"]


def short(z):
    return D_.meta[z]["short"]


def label(z):
    """How a zone is called in a sentence."""
    m = D_.meta[z]
    if m["country"] == "JP":
        return "Japan's system price" if z == "JP-SYS" else f"Japan {m['name']}"
    if m["country"] == "AU":
        return m["name"]
    if m["country"] == "NZ":
        return "New Zealand's " + ("North Island" if z == "NZ-NI" else "South Island")
    return "Singapore"


def loc(z, v, dp=None):
    """A local price as published: ¥24.6/kWh, A$95/MWh, S$263/MWh."""
    m = D_.meta[z]
    s = SYM[m["ccy"]]
    if dp is None:
        dp = 2 if m["unit"] == "JPY/kWh" else 0
    unit = "/kWh" if m["unit"] == "JPY/kWh" else "/MWh"
    return ("−" if v < 0 else "") + s + f"{abs(v):,.{dp}f}" + unit


def signed(v, dp=0):
    """+€12 / −€7; a change that rounds to zero is shown as ±€0."""
    if round(abs(v), dp) == 0:
        return "±€0"
    return ("+" if v > 0 else "−") + "€" + f"{abs(v):,.{dp}f}"


def loc_u(z, v):
    """loc() with the unit in a span, so narrow screens can drop it (the column head says Local)."""
    s = loc(z, v)
    i = s.rindex("/")
    return s[:i] + '<span class="u">' + s[i:] + "</span>"


def loc_signed(z, v):
    m = D_.meta[z]
    dp = 2 if m["unit"] == "JPY/kWh" else 0
    if round(abs(v), dp) == 0:
        return "±" + SYM[m["ccy"]] + "0"
    return ("+" if v > 0 else "−") + SYM[m["ccy"]] + f"{abs(v):,.{dp}f}"


def ordinal(n):
    return f"{n}{'th' if 4 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def nem_avg(vals):
    have = [vals[z] for z in NEM if z in vals]
    return (sum(have) / len(have), len(have)) if have else (None, 0)


# ---------------------------------------------------------------- findings
def finding_records(D):
    """The zone whose daily price (local currency) is its highest or lowest for the longest time."""
    best = None
    today = D_.L[D]
    days = sorted(d for d in D_.L if d < D)
    for z, v in today.items():
        have = [d for d in days if z in D_.L[d]]
        if not have:
            continue
        for kind in ("high", "low"):
            since = None
            for d in reversed(have):
                p = D_.L[d][z]
                if (kind == "high" and p >= v) or (kind == "low" and p <= v):
                    since = d
                    break
            span = (date.fromisoformat(D) - date.fromisoformat(since or have[0])).days
            if since is None:
                span += 10000
            if span >= 45 and (best is None or span > best[0]):
                best = (span, z, kind, v, since, have[0])
    if not best:
        return None
    span, z, kind, v, since, first = best
    word = "highest" if kind == "high" else "lowest"
    if since is None:
        return f"{label(z)} averaged {loc(z, v)}, its {word} daily price since our records start ({nice_day(first, True)})."
    return f"{label(z)} averaged {loc(z, v)}, its {word} daily price since {nice_day(since, True)}."


def finding_japan(D, E):
    L = D_.L[D]
    areas = {z: L[z] for z in JP_AREAS if z in L}
    if len(areas) < 9 or "JP-SYS" not in L:
        return None
    hi, lo = max(areas, key=areas.get), min(areas, key=areas.get)
    gap = areas[hi] - areas[lo]
    groups = {}
    for z, v in areas.items():
        groups.setdefault(round(v, 2), []).append(short(z))
    if gap < 0.05:
        return f"Japan cleared as one market: all nine areas at {loc('JP-SYS', areas[hi])} ({eur(E[hi])}/MWh)."
    s = (f"Japan's areas split by {SYM['JPY']}{gap:.2f}/kWh: {short(hi)} was dearest at {loc(hi, areas[hi])} "
         f"({eur(E[hi])}) and {short(lo)} cheapest at {loc(lo, areas[lo])} ({eur(E[lo])}); the system price was "
         f"{loc('JP-SYS', L['JP-SYS'])}.")
    tk, ks = areas["JP-TKY"], areas["JP-KNS"]
    if abs(tk - ks) >= 0.5:
        s += f" East (Tokyo) {'over' if tk > ks else 'under'} west (Kansai) by {SYM['JPY']}{abs(tk - ks):.2f}/kWh."
    return s


def finding_nem(D):
    L, NEGd, HId, LOd = D_.L[D], D_.NEG[D], D_.HI[D], D_.LO[D]
    out = []
    regs = [z for z in NEM if z in L]
    if not regs:
        return out
    neg = sorted(((NEGd[z], z) for z in regs if NEGd.get(z, 0) >= 0.05), reverse=True)
    if neg:
        share, z = neg[0]
        others = [f"{short(z2)} {s2 * 100:.0f}%" for s2, z2 in neg[1:]]
        out.append(f"Negative prices in {share * 100:.0f}% of {short(z)}'s 5-minute intervals (low {loc(z, LOd[z])})"
                   + (f"; also {join_and(others)}." if others else "."))
    z = max(regs, key=lambda z: HId[z])
    if HId[z] >= 300:
        out.append(f"{name(z)} hit {loc(z, HId[z])} in its highest 5-minute interval; its day averaged {loc(z, L[z])}.")
    return out


def finding_nz(D, E):
    L = D_.L[D]
    if "NZ-NI" not in L or "NZ-SI" not in L:
        return None
    ni, si = L["NZ-NI"], L["NZ-SI"]
    gap = ni - si
    avg = D_.nz_all.get(D)
    tail = f" The average over all nodes was NZ${avg:,.0f}/MWh." if avg is not None else ""
    if abs(gap) < 2:
        return f"New Zealand's two islands priced alike: Otahuhu {loc('NZ-NI', ni)}, Benmore {loc('NZ-SI', si)}." + tail
    return (f"New Zealand's North Island (Otahuhu, {loc('NZ-NI', ni)}) was {'above' if gap > 0 else 'below'} the "
            f"South Island (Benmore, {loc('NZ-SI', si)}) by NZ${abs(gap):,.0f}/MWh." + tail)


def finding_sg(D, prev):
    L = D_.L[D]
    if "SG" not in L:
        return None
    s = f"Singapore's USEP averaged {loc('SG', L['SG'])}"
    if prev and "SG" in D_.L.get(prev, {}):
        s += f" ({loc_signed('SG', L['SG'] - D_.L[prev]['SG'])} on the day before)"
    s += f", with a half-hour high of {loc('SG', D_.HI[D]['SG'])}"
    tpc = D_.extra.get(D, {}).get("SG_tpc")
    if tpc:
        s += f"; the Temporary Price Cap applied in {tpc} of 48 periods"
    return s + "."


def finding_kr(D, prev):
    L = D_.L[D]
    if "KR" not in L:
        return None
    s = f"South Korea's SMP averaged {loc('KR', L['KR'])}"
    if prev and "KR" in D_.L.get(prev, {}):
        s += f" ({loc_signed('KR', L['KR'] - D_.L[prev]['KR'])} on the day before)"
    s += f", from {loc('KR', D_.LO[D]['KR'])} to {loc('KR', D_.HI[D]['KR'])} across the day's hours"
    if "KR-JJ" in L:
        g = L["KR-JJ"] - L["KR"]
        s += ("; Jeju matched the mainland" if abs(g) < 100 else f"; Jeju averaged {loc('KR-JJ', L['KR-JJ'])}")
    return s + "."


def finding_my(D, prev):
    L = D_.L[D]
    if "MY" not in L:
        return None
    fc = D_.status.get(D, {}).get("SBMY") == "forecast"
    s = f"Peninsular Malaysia's {'forecast ' if fc else ''}SMP averaged {loc('MY', L['MY'])}"
    if prev and "MY" in D_.L.get(prev, {}):
        s += f" ({loc_signed('MY', L['MY'] - D_.L[prev]['MY'])} on the day before)"
    return s + f", from {loc('MY', D_.LO[D]['MY'])} to {loc('MY', D_.HI[D]['MY'])} across the half-hours."


def finding_ph(D, prev):
    L = D_.L[D]
    if "PH-SYS" not in L:
        return None
    s = f"The Philippines' system load-weighted price averaged {loc('PH-SYS', L['PH-SYS'])}"
    if prev and "PH-SYS" in D_.L.get(prev, {}):
        s += f" ({loc_signed('PH-SYS', L['PH-SYS'] - D_.L[prev]['PH-SYS'])} on the day before)"
    reg = [(z, L[z]) for z in ("PH-LUZ", "PH-VIS", "PH-MIN") if z in L]
    if len(reg) == 3:
        hi, lo = max(reg, key=lambda x: x[1]), min(reg, key=lambda x: x[1])
        s += f"; {short(hi[0])} was the most expensive at {loc(hi[0], hi[1])} and {short(lo[0])} cheapest at {loc(lo[0], lo[1])}"
    neg = [short(z) for z in ("PH-LUZ", "PH-VIS", "PH-MIN") if z in L and (D_.LO[D].get(z) or 0) < 0]
    if neg:
        s += f"; prices went below zero in {neg[0] if len(neg) == 1 else ', '.join(neg[:-1]) + ' and ' + neg[-1]}"
    return s + "."


def finding_in(D, prev):
    L = D_.L[D]
    if "IN" not in L:
        return None
    s = f"India's IEX day-ahead price averaged {loc('IN', L['IN'])}"
    if prev and "IN" in D_.L.get(prev, {}):
        s += f" ({loc_signed('IN', L['IN'] - D_.L[prev]['IN'])} on the day before)"
    hi, lo = D_.HI[D]["IN"], D_.LO[D]["IN"]
    s += f", from {loc('IN', lo)} to {loc('IN', hi)} across its 15-minute blocks"
    if hi >= IEX_CAP:
        s += f", touching the ₹{IEX_CAP:,}/MWh price ceiling"
    return s + "."


def finding_wa(D, E):
    L = D_.L[D]
    if "AU-WA" not in L:
        return None
    avg, n = nem_avg(L)
    if avg is None:
        return None
    return (f"Western Australia (WEM) averaged {loc('AU-WA', L['AU-WA'])}, "
            f"{'above' if L['AU-WA'] > avg else 'below'} the eastern NEM's regional average of A${avg:,.0f}/MWh.")


def streak(D, pick):
    E = D_.eur_day(D)
    zt = pick(E, key=E.get)
    n, d = 0, date.fromisoformat(D)
    while d.isoformat() in D_.L:
        e = D_.eur_day(d.isoformat())
        if len(e) < 10 or pick(e, key=e.get) != zt:
            break
        n += 1
        d -= timedelta(days=1)
    return zt, n


# ---------------------------------------------------------------- map
def panel_svg(key, panel, values, partial, tip, ramp, bucket):
    x0, y0, sc = PLACE[key]
    s = [f'<g transform="translate({x0} {y0}) scale({sc})">']
    for c in panel["context"]:
        s.append(f'<path d="{c["d"]}" fill="#e3e8ed" stroke="#b9c2cc" stroke-width="0.6" vector-effect="non-scaling-stroke"/>')
    for z, g in panel["zones"].items():
        v = values.get(z)
        fill = "#e3e8ed" if v is None else ramp[bucket(v)]
        t = f"{name(z)}: " + ("no price" if v is None else tip(z, v) + (" *" if z in partial else ""))
        s.append(f'<path d="{g["d"]}" fill="{fill}" stroke="#ffffff" stroke-width="1" vector-effect="non-scaling-stroke">'
                 f'<title>{html.escape(t)}</title></path>')
    s.append("</g>")
    return "".join(s)


def labels_svg(key, panel, values, partial, ramp, bucket):
    x0, y0, sc = PLACE[key]
    s = []
    for z, g in panel["zones"].items():
        v = values.get(z)
        if v is None:
            continue
        fill = ramp[bucket(v)]
        lx, ly = LABEL_AT.get(z, (g["x"], g["y"]))
        X, Y = x0 + lx * sc, y0 + ly * sc
        if z in LABEL_AT:   # away from the zone: a leader line from the label to the zone's centre, and a white halo
            cx, cy = x0 + g["x"] * sc, y0 + g["y"] * sc
            if (cx - X) ** 2 + (cy - Y) ** 2 > 30 ** 2:
                s.append(f'<line x1="{X:.1f}" y1="{Y:.1f}" x2="{cx:.1f}" y2="{cy:.1f}" stroke="#3b4653" stroke-width="1" '
                         f'stroke-opacity=".6" vector-effect="non-scaling-stroke"/><circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.2" fill="#3b4653"/>')
                fill = "#ffffff"
        ink = ink_for(fill)
        s.append(f'<g class="lab" font-size="15" fill="{ink}" stroke="{fill}" stroke-width=".27em" stroke-linejoin="round" '
                 f'paint-order="stroke" text-anchor="middle" pointer-events="none">'
                 f'<text class="nm" x="{X:.1f}" y="{Y:.1f}" dy="-.21em" font-size=".86em" opacity=".85">{html.escape(short(z))}</text>'
                 f'<text class="pr" x="{X:.1f}" y="{Y:.1f}" dy=".86em" font-weight="700">{eur(v)}{"*" if z in partial else ""}</text></g>')
    return "".join(s)


def box_svg(x, y, title, value, ch, sub, dark=False, ax="center", ay="center"):
    w = max(6.0, max(len(title) * 0.42, len(value) * 0.86, len(ch or "") * 0.46, len(sub) * 0.38) + 1.4)
    h = 4.95 if ch else 4.1
    rx = {"center": -w / 2, "right": -w, "left": 0}[ax]
    ry = {"center": -h / 2, "top": 0, "bottom": -h}[ay]
    bg, fg, fg2 = ("#0f1722", "#ffffff", "#c9d2dc") if dark else ("#ffffff", "#0f1722", "#3b4653")
    rows = [(".72", "1.25", "700", fg2, title, ' letter-spacing=".1em"'), ("1.45", "2.7", "700", fg, value, "")]
    if ch:
        rows.append((".8", "3.65", "600", fg2, ch, ""))
    rows.append((".66", f"{h - 0.55:.2f}", "500", "#7b8694" if not dark else "#9aa6b2", sub, ""))
    txt = "".join(f'<text x="{(rx + w / 2) / float(f):.2f}em" y="{(ry + float(yy)) / float(f):.2f}em" font-size="{f}em" '
                  f'font-weight="{wt}" fill="{c}"{ex}>{html.escape(t)}</text>' for f, yy, wt, c, t, ex in rows)
    return (f'<g class="box" transform="translate({x:.1f} {y:.1f})" font-size="20" text-anchor="middle" pointer-events="none">'
            f'<rect x="{rx:.2f}em" y="{ry:.2f}em" width="{w:.2f}em" height="{h:.2f}em" rx=".45em" fill="{bg}" '
            f'fill-opacity="{1 if dark else .95}" stroke="#0f1722" stroke-width="1.6" vector-effect="non-scaling-stroke"/>{txt}</g>')


def map_svg(mapdata, values, partial, title, tip, boxes):
    """One canvas: Japan on the left; Singapore (inset) above Australia, New Zealand (inset) to Australia's south-east."""
    on_map = {z for p in mapdata["panels"].values() for z in p["zones"]}
    ramp, bucket, b0, step, nb = colour_scale([v for z, v in values.items() if z in on_map])   # India isn't on the map yet
    W, H = CANVAS
    s = [f'<svg class="map" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}">']
    P = mapdata["panels"]
    for key in ("JP", "AU", "NZ", "SG"):
        if key in INSETS:   # a dashed frame: this panel is drawn at its own scale
            x0, y0, sc = PLACE[key]
            vb = P[key]["viewBox"]
            s.append(f'<rect x="{x0 - 6}" y="{y0 - 6}" width="{vb[2] * sc + 12:.1f}" height="{vb[3] * sc + 12:.1f}" rx="8" fill="#ffffff" '
                     f'stroke="#b9c2cc" stroke-dasharray="4 3" vector-effect="non-scaling-stroke"/>'
                     f'<text x="{x0 + vb[2] * sc / 2:.1f}" y="{y0 - 12}" font-size="13" text-anchor="middle" fill="#7b8694" '
                     f'font-weight="600" letter-spacing=".06em">{INSETS[key]}</text>')
        s.append(panel_svg(key, P[key], values, partial, tip, ramp, bucket))
    for key in ("JP", "AU", "NZ", "SG"):
        s.append(labels_svg(key, P[key], values, partial, ramp, bucket))
    for key, (title_, val, ch, sub, dark) in boxes.items():
        if val is None:
            continue
        bx, by, ax, ay = BOX_AT[key]
        s.append(box_svg(bx, by, title_, eur(val), ch, sub, dark, ax, ay))
    s.append("</svg>")
    legend = ['<div class="legend">']
    for k in range(nb):
        lo = b0 + k * step
        lab = f"{lo:g}" if k < nb - 1 else f"{lo:g}–{lo + step:g}"
        legend.append(f'<div><span style="background:{ramp[k]}"></span><em>{"€" if k == 0 else ""}{lab}</em></div>')
    legend.append("</div>")
    chips = "".join(f'<div class="{"dk" if dark else ""}"><b>{html.escape(t)}</b><strong>{eur(val)}</strong><span>{html.escape(ch or "")}</span></div>'
                    for t, val, ch, sub, dark in boxes.values() if val is not None)
    return "".join(s) + "".join(legend) + (f'<div class="chips">{chips}</div>' if chips else "")


# ---------------------------------------------------------------- tables
def table(rows, head, fmt=lambda z, v: eur(v), extra=None):
    out = [f'<table><thead><tr><th colspan="2">{html.escape(head)}</th></tr></thead><tbody>']
    for z, v in rows:
        out.append(f'<tr><td><b>{html.escape(short(z))}</b> <span>{html.escape(COUNTRY[D_.meta[z]["country"]] if D_.meta[z]["country"] != "SG" else "USEP")}</span></td>'
                   f'<td class="num">{fmt(z, v)}{extra(z) if extra else ""}</td></tr>')
    out.append("</tbody></table>")
    return "".join(out)


def all_zones_table(D, E, prev, R):
    L, LO, HI, NEG = D_.L[D], D_.LO[D], D_.HI[D], D_.NEG[D]
    rows = []
    market = None
    nz_row = None
    if D in D_.nz_all:
        v = D_.nz_all[D]
        ch = signed((v - D_.nz_all[prev]) / D_.rate("NZD", D)[1]) if prev in D_.nz_all else ""
        nz_row = (f'<tr class="avg"><td><b>NZ average</b> <span>all nodes</span></td><td class="num">NZ${v:,.0f}<span class="u">/MWh</span></td>'
                  f'<td class="num">{eur(v / D_.rate("NZD", D)[1])}</td><td class="num">{ch}</td><td></td><td></td><td></td></tr>')
    for z in D_.zones:
        if z not in L:
            continue
        m = D_.meta[z]["market"]
        if m != market:
            rows.append(f'<tr class="grp"><td colspan="7">{html.escape(D_.markets[m]["name"])} · {html.escape(D_.markets[m]["interval"])}'
                        f'{" · " + D_.status[D][m] if m in D_.status.get(D, {}) else ""}</td></tr>')
            market = m
        ch = ""
        if prev and z in D_.L.get(prev, {}):
            ch = signed(D_.to_eur(z, L[z] - D_.L[prev][z], D))
        rows.append(f'<tr><td><b>{html.escape(short(z))}</b></td><td class="num">{loc_u(z, L[z])}</td><td class="num">{eur(E[z])}</td>'
                    f'<td class="num">{ch}</td><td class="num">{loc(z, LO[z]).rsplit("/", 1)[0]}</td>'
                    f'<td class="num">{loc(z, HI[z]).rsplit("/", 1)[0]}</td><td class="num">{NEG[z] * 100:.0f}%</td></tr>')
        if z == "NZ-SI" and nz_row:
            rows.append(nz_row)
    rates = " · ".join(f"{c} {R[c][1]:,.2f}" for c in ("JPY", "AUD", "NZD", "SGD", "INR", "CNY", "KRW", "MYR", "PHP") if R.get(c))
    return (f'<div class="tscroll"><table class="all"><thead><tr><th>Zone</th><th class="num">Local</th><th class="num">€/MWh</th>'
            f'<th class="num"><span class="lg">vs day before</span><span class="sm">±day</span></th>'
            f'<th class="num">Low</th><th class="num">High</th><th class="num">&lt;0</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            f'<p class="tnote">Low and high: the day\'s cheapest and dearest interval (5 minutes in the NEM and the Philippines, 15 minutes in India, hourly in Guangdong and South Korea, 30 minutes elsewhere), in local currency. '
            f'&lt;0: share of intervals with a negative price. Euro at the ECB reference rate of {nice_day(R["JPY"][0], True)} (per euro: {rates}).</p>')


# ---------------------------------------------------------------- issue
def build(D, out_dir, pdf, skip_done=False):
    global D_
    D_ = Data()
    mapdata = load_json("apac-map.json")
    if D not in D_.L or len(D_.L[D]) < 6:
        if skip_done:
            print(f"No Asia-Pacific prices for {D} yet: no issue.")
            return False
        raise SystemExit(f"No Asia-Pacific prices for {D}.")
    # never anything after the issue's day, except Japan's already-cleared days for the box
    ahead = {d: v for d, v in D_.L.items() if d > D}
    for d in list(D_.L):
        if d > D:
            del D_.L[d]
    L = D_.L[D]
    meta_path = os.path.join(out_dir, D, "issue.json")
    if skip_done and os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            done = json.load(f)
        if done.get("zones", 0) >= len(L) and (not pdf or done.get("pdf")):
            print(f"The Asia-Pacific issue for {D} is already built with {done['zones']} zones: left as it is.")
            return False
    Dd = date.fromisoformat(D)
    prev = (Dd - timedelta(days=1)).isoformat()
    if prev not in D_.L:
        prev = None
    E = D_.eur_day(D)
    R = {c: D_.rate(c, D) for c in ("JPY", "AUD", "NZD", "SGD", "INR", "CNY", "KRW", "MYR", "PHP")}
    status = D_.status.get(D, {})

    # ---- the day
    cheap = sorted(E.items(), key=lambda kv: kv[1])[:7]
    dear = sorted(E.items(), key=lambda kv: -kv[1])[:7]
    lo_z, hi_z = cheap[0][0], dear[0][0]
    moves = {z: D_.to_eur(z, L[z] - D_.L[prev][z], D) for z in L if prev and z in D_.L[prev]}
    ups = sorted(moves.items(), key=lambda kv: -kv[1])[:3]
    downs = sorted(moves.items(), key=lambda kv: kv[1])[:3]
    findings = [f"Most expensive: {label(hi_z)} at {eur(E[hi_z])}/MWh ({loc(hi_z, L[hi_z])}). Cheapest: {label(lo_z)} at "
                f"{eur(E[lo_z])}/MWh ({loc(lo_z, L[lo_z])})."]
    big = None
    if ups and downs:
        zu, vu = ups[0]
        zd, vd = downs[0]
        z, v = (zu, vu) if abs(vu) >= abs(vd) else (zd, vd)
        if abs(v) >= 5:
            big = (f"Biggest change from the day before: {label(z)}, {signed(v)} to {eur(E[z])} "
                   f"({loc_signed(z, L[z] - D_.L[prev][z])} to {loc(z, L[z])}).")
    rec = finding_records(D)
    jp = finding_japan(D, E)
    nem = finding_nem(D)
    nz = finding_nz(D, E)
    sg = finding_sg(D, prev)
    ind = finding_in(D, prev)
    kr = finding_kr(D, prev)
    my = finding_my(D, prev)
    ph = finding_ph(D, prev)
    wa = finding_wa(D, E)
    streaks = []
    for pick, word in ((min, "cheapest"), (max, "most expensive")):
        z, n = streak(D, pick)
        if n >= 3:
            streaks.append(f"{label(z)} is the region's {word} zone for the {ordinal(n)} day running.")
    key = [findings[0]] + [x for x in (rec, big, jp, nem[0] if nem else None, sg) if x]
    key = list(dict.fromkeys(key))[:5]
    rest = [x for x in [jp, *nem, nz, wa, sg, ind, kr, my, ph, *streaks, big, rec] if x and x not in key]
    rest = list(dict.fromkeys(rest))

    # Japan: the days its auction has already cleared
    jp_ahead = []
    for k in (1, 2):
        d2 = (Dd + timedelta(days=k)).isoformat()
        v = ahead.get(d2, {})
        if "JP-SYS" in v:
            jp_ahead.append((d2, v))

    # ---- month and year so far: both periods at the issue day's exchange rate, so changes are price changes
    m0 = Dd.replace(day=1).isoformat()
    lm_end = Dd.replace(day=1) - timedelta(days=1)
    mon = D_.period(m0, D, D)
    lmon = D_.period(lm_end.replace(day=1).isoformat(), lm_end.isoformat(), D)
    yr = D_.period(Dd.replace(month=1, day=1).isoformat(), D, D)
    ly = D_.period(f"{Dd.year - 1}-01-01", f"{Dd.year - 1}-12-31", D)
    monv = {z: v[0] for z, v in mon.items()}
    yrv = {z: v[0] for z, v in yr.items()}
    mon_part = {z for z, v in mon.items() if v[3]}
    yr_part = {z for z, v in yr.items() if v[3]}
    vs_m = {z: monv[z] - lmon[z][0] for z in monv if z in lmon and not lmon[z][3]}
    vs_y = {z: yrv[z] - ly[z][0] for z in yrv if z in ly and not ly[z][3] and not yr[z][3]}

    def period_findings(vals, part, vs, then_word, prevp, nzv=None):
        f = []
        zl, zh = min(vals, key=vals.get), max(vals, key=vals.get)
        f.append(f"Cheapest so far: {label(zl)} at {eur(vals[zl])}{'*' if zl in part else ''}. "
                 f"Most expensive: {label(zh)} at {eur(vals[zh])}{'*' if zh in part else ''}.")
        if vs:
            up = sum(1 for v in vs.values() if v > 0)
            zb = max(vs, key=lambda z: abs(vs[z]))
            pc = (vals[zb] - vs[zb])
            f.append(f"Against {then_word}, prices are up in {up} of {len(vs)} zones. The biggest change: {label(zb)}, "
                     f"{signed(vs[zb])} ({(vs[zb] / pc * 100 if pc else 0):+.0f}%).")
        bits = []
        if "JP-SYS" in vals:
            bits.append(f"Japan (system) {eur(vals['JP-SYS'])}")
        nv, n = nem_avg(vals)
        if nv is not None:
            bits.append(f"NEM {eur(nv)}")
        if "AU-WA" in vals:
            bits.append(f"WA {eur(vals['AU-WA'])}")
        if nzv is not None:
            bits.append(f"New Zealand {eur(nzv)} (all nodes)")
        if "SG" in vals:
            bits.append(f"Singapore {eur(vals['SG'])}")
        if "IN" in vals:
            bits.append(f"India {eur(vals['IN'])}")
        if "CN-GD" in vals:
            bits.append(f"Guangdong {eur(vals['CN-GD'])}")
        if "KR" in vals:
            bits.append(f"South Korea {eur(vals['KR'])}")
        if "MY" in vals:
            bits.append(f"Malaysia {eur(vals['MY'])}")
        if "PH-SYS" in vals:
            bits.append(f"Philippines {eur(vals['PH-SYS'])} (system)")
        if bits:
            f.append("Market by market: " + ", ".join(bits) + ". (NEM: simple average of its five regions.)")
        return f

    _nzm = D_.nz_avg(m0, D, D)
    _nzy = D_.nz_avg(Dd.replace(month=1, day=1).isoformat(), D, D)
    mf = period_findings(monv, mon_part, vs_m, f"the whole of {MONTHS[lm_end.month - 1]}", lmon, _nzm[0] if _nzm else None)
    yf = period_findings(yrv, yr_part, vs_y, f"the whole of {Dd.year - 1}", ly, _nzy[0] if _nzy else None)

    # ---- maps
    def boxes(vals, then, then_word, nz_now, nz_then, sg_sub):
        """The market boxes on a map: price and change for Japan's system price, the NEM average, New Zealand's
        all-node average and Singapore's USEP."""
        def ch(a, b):
            return (signed(a - b) + " vs " + then_word) if a is not None and b is not None else None
        nv, n = nem_avg(vals)
        nt, _ = nem_avg(then)
        return {"JP": ("JAPAN · SYSTEM PRICE", vals.get("JP-SYS"), ch(vals.get("JP-SYS"), then.get("JP-SYS")), "JEPX day-ahead", True),
                "AU": ("NEM AVERAGE", nv, ch(nv, nt), f"mean of {n} regions", False),
                "NZ": ("NZ AVERAGE", nz_now, ch(nz_now, nz_then), "all nodes", False),
                "SG": ("SINGAPORE · USEP", vals.get("SG"), ch(vals.get("SG"), then.get("SG")), sg_sub, False)}

    rNZ = D_.rate("NZD", D)[1]
    nz_d = D_.nz_all.get(D)
    nz_d = nz_d / rNZ if nz_d is not None else None
    nz_p = D_.nz_all.get(prev) if prev else None
    nz_p = nz_p / rNZ if nz_p is not None else None
    nz_lm = D_.nz_avg(lm_end.replace(day=1).isoformat(), lm_end.isoformat(), D)
    nz_ly = D_.nz_avg(f"{Dd.year - 1}-01-01", f"{Dd.year - 1}-12-31", D)
    ok = lambda x: x[0] if x and not x[2] else None   # noqa: E731

    tip_day = lambda z, v: f"{eur(v, 2)}/MWh · {loc(z, L[z], 2 if D_.meta[z]['unit'] != 'JPY/kWh' else 2)}"   # noqa: E731
    prevE = {z: D_.to_eur(z, D_.L[prev][z], D) for z in D_.L[prev]} if prev else {}
    day_map = map_svg(mapdata, E, set(), f"Spot prices on {nice_day(D, True)}", tip_day,
                      boxes(E, prevE, "day before", nz_d, nz_p, "provisional (EMC)" if "NEMS" in status else "EMC"))
    lmv = {z: v[0] for z, v in lmon.items() if not v[3]}
    lyv = {z: v[0] for z, v in ly.items() if not v[3]}
    mon_map = map_svg(mapdata, monv, mon_part, f"Average prices, 1–{Dd.day} {MONTHS[Dd.month - 1]}",
                      lambda z, v: f"{eur(v, 2)}/MWh average · {loc(z, mon[z][1], 2)}", boxes(monv, lmv, MONS[lm_end.month - 1], _nzm[0] if _nzm else None, ok(nz_lm), "EMC"))
    yr_map = map_svg(mapdata, yrv, yr_part, f"Average prices, 1 Jan–{nice_day(D)}",
                     lambda z, v: f"{eur(v, 2)}/MWh average · {loc(z, yr[z][1], 2)}", boxes(yrv, lyv, str(Dd.year - 1), _nzy[0] if _nzy else None, ok(nz_ly), "EMC"))

    # ---- status line
    stat = []
    for m, s in sorted(status.items()):
        if m == "NEMS":
            stat.append("Singapore's prices are provisional (EMC real-time prices; final prices follow six business days after the day)")
        elif m == "NZEM":
            stat.append("New Zealand's prices are interim (final once no pricing error claim is made, normally by 2 pm the next business day)")
        elif m == "SBMY":
            stat.append("Malaysia's price is Single Buyer's forecast SMP; the actual SMP is published later, about a month at a time, and replaces it in the data")
        elif m == "WESM":
            stat.append("The Philippines' prices are IEMOP's original (interim) load-weighted prices; the final prices follow about three weeks later")
    missing = [z for z in D_.zones if z not in L]

    star = lambda part: (lambda z: "*" if z in part else "")   # noqa: E731
    li = lambda xs: "".join(f"<li>{html.escape(x)}</li>" for x in xs)   # noqa: E731
    n_ctry = len({D_.meta[z]["country"] for z in L})
    pdf_name = f"asia-pacific-spot-price-daily-{D}.pdf"
    stamp = datetime.now(ZoneInfo("Europe/Helsinki")).strftime("%Y%m%d%H%M")   # a rebuilt PDF gets a fresh link, past any cache
    title = f"Asia-Pacific Spot Price Daily · {WDAYS[Dd.weekday()]} {Dd.day} {MONTHS[Dd.month - 1]} {Dd.year}"
    pub = Dd + timedelta(days=1)

    ahead_html = ""
    if jp_ahead:
        cells = []
        for d2, v in jp_ahead:
            x = date.fromisoformat(d2)
            e = lambda z: eur(D_.to_eur(z, v[z], min(d2, max(D_.fx_days))))   # noqa: E731
            cells.append(f'<div><b>{WDAYS[x.weekday()][:3]} {x.day} {MONS[x.month - 1]}</b>'
                         f'<span>System {e("JP-SYS")} · {loc("JP-SYS", v["JP-SYS"])}</span>'
                         f'<span>Tokyo {e("JP-TKY")} · Kansai {e("JP-KNS")}</span></div>')
        ahead_html = ('<div class="ahead"><div class="hd">Already cleared in Japan</div>'
                      '<p>JEPX\'s day-ahead auction closes at 10:00 JST for the next day, so these days are known:</p>'
                      f'<div class="cells">{"".join(cells)}</div></div>')

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@800&family=Instrument+Sans:wght@400;600;700&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
:root {{ --ink:#0f1722; --ink-2:#3b4653; --muted:#7b8694; --line:#dde3e9; --bg:#edf0f3; --surface:#fff; --accent:#c2410c;
  --f-display:"Big Shoulders Display","Arial Narrow",Impact,sans-serif; --f-body:"Instrument Sans","Segoe UI",system-ui,sans-serif;
  --f-mono:"JetBrains Mono",ui-monospace,Consolas,monospace; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 var(--f-body); }}
main {{ max-width: 900px; margin: 0 auto; padding: 24px 16px 48px; }}
header {{ display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 8px 16px; margin-bottom: 14px; }}
.wordmark {{ font-family: var(--f-display); font-weight: 800; font-size: 40px; line-height: .9; text-transform: uppercase; letter-spacing: .01em; }}
.wordmark span {{ color: var(--accent); }}
.date {{ font-family: var(--f-mono); font-size: 14px; color: var(--ink-2); }}
.actions {{ font-size: 13.5px; }}
.actions a {{ color: var(--accent); font-weight: 600; text-decoration: none; margin-left: 12px; }}
.status {{ background: #fff7e0; border: 1px solid #f0d58a; border-radius: 10px; padding: 8px 12px; font-size: 13px; margin-bottom: 14px; }}
section {{ background: var(--surface); border-radius: 14px; padding: 18px 20px; margin-bottom: 14px; box-shadow: 0 1px 2px rgba(15,23,34,.06); }}
h2 {{ font-family: var(--f-display); font-weight: 800; text-transform: uppercase; letter-spacing: .03em; font-size: 22px; line-height: 1; margin: 0 0 10px; }}
h2 small {{ font-family: var(--f-body); font-weight: 600; text-transform: none; letter-spacing: 0; font-size: 14px; color: var(--muted); margin-left: 6px; }}
h3 {{ font-size: 13px; text-transform: uppercase; letter-spacing: .08em; color: var(--ink-2); margin: 16px 0 4px; }}
.cmp {{ margin: -4px 0 8px; font-size: 12.5px; color: var(--ink-2); border-left: 3px solid var(--accent); padding: 1px 0 1px 8px; }}
ul.find {{ margin: 0; padding-left: 18px; }} ul.find li {{ margin: 4px 0; }}
.key ul.find li {{ font-size: 15.5px; }}
.map {{ width: 100%; height: auto; display: block; }}
.legend {{ display: flex; gap: 2px; margin: 6px 0 2px; }}
.legend div {{ flex: 1; }} .legend span {{ display: block; height: 10px; border-radius: 3px; }}
.legend em {{ font-style: normal; font-family: var(--f-mono); font-size: 11px; color: var(--muted); }}
.grid {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; margin-top: 12px; align-items: start; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th {{ text-align: left; font-size: 12px; color: var(--muted); font-weight: 600; border-bottom: 1px solid var(--line); padding: 4px 0; }}
td {{ padding: 3px 0; border-bottom: 1px solid var(--line); }}
td span {{ color: var(--muted); }} td span.u {{ color: inherit; }}
.grid td:first-child {{ width: 100%; max-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
td.num, th.num {{ text-align: right; font-family: var(--f-mono); white-space: nowrap; padding-left: 10px; }}
td.num {{ font-weight: 700; }}
table.all td.num {{ font-weight: 500; }} table.all td.num:nth-child(3) {{ font-weight: 700; }}
table.all tr.avg td {{ color: var(--ink-2); font-style: italic; }}
table.all tr.grp td {{ font-size: 11.5px; color: var(--muted); font-weight: 600; padding-top: 9px; border-bottom-color: var(--ink-2); }}
.tscroll {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
th .sm {{ display: none; }}
.tnote {{ font-size: 11.5px; color: var(--muted); margin: 5px 0 0; line-height: 1.4; }}
.ahead {{ margin-top: 12px; border: 1.5px solid var(--ink); border-radius: 10px; padding: 8px 12px; }}
.ahead .hd {{ font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; }}
.ahead p {{ margin: 2px 0 6px; font-size: 12.5px; color: var(--ink-2); }}
.ahead .cells {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
.ahead .cells div {{ background: var(--bg); border-radius: 8px; padding: 5px 9px; }}
.ahead b {{ display: block; font-family: var(--f-mono); font-size: 12.5px; }}
.ahead span {{ display: block; font-size: 13px; }}
.note {{ font-size: 12px; color: var(--muted); margin-top: 8px; }}
footer {{ font-size: 12px; color: var(--muted); line-height: 1.55; }}
footer a {{ color: var(--muted); }}
.map.small .nm {{ display: none; }}
.chips {{ display: none; grid-template-columns: 1fr 1fr; gap: 6px; margin-top: 8px; }}
.chips div {{ border: 1.5px solid var(--ink); border-radius: 8px; padding: 4px 2px; text-align: center; line-height: 1.2; }}
.chips div.dk {{ background: var(--ink); color: #fff; }} .chips b {{ display: block; font-size: 10px; letter-spacing: .08em; }}
.chips strong {{ display: block; font-size: 17px; }} .chips span {{ display: block; font-size: 11px; opacity: .8; }}
@media (max-width: 640px) {{ svg.map g.box {{ display: none; }} .chips {{ display: grid; }} .grid {{ grid-template-columns: 1fr; }} .wordmark {{ font-size: 30px; }} section {{ padding: 14px; }}
  table.all {{ font-size: 11px; }} table.all td.num, table.all th.num {{ padding-left: 7px; }} table.all .u {{ display: none; }}
  table.all th .lg {{ display: none; }} table.all th .sm {{ display: inline; }} table.all td:first-child {{ word-break: break-word; }} }}
@page {{ size: A4; margin: 11mm; }}
@media print {{ body {{ background: #fff; font-size: 11.5px; }} main {{ max-width: none; padding: 0; }} .actions {{ display: none; }}
  header {{ margin-bottom: 8px; }} .wordmark {{ font-size: 32px; }} .status {{ padding: 4px 10px; font-size: 11px; margin-bottom: 8px; }}
  section {{ box-shadow: none; border: 1px solid var(--line); break-inside: avoid; page-break-inside: avoid; padding: 10px 14px; margin-bottom: 8px; }}
  h2 {{ font-size: 18px; margin-bottom: 6px; }} .key ul.find li {{ font-size: 12.5px; }} ul.find li {{ margin: 2px 0; }}
  .map {{ max-height: 92mm; width: auto; margin: 0 auto; }} svg.map g.lab {{ font-size: 19px; }}
  .legend {{ max-width: 120mm; margin: 4px auto 0; }}
  .grid {{ margin-top: 6px; gap: 10px; }} table {{ font-size: 10.5px; }} td {{ padding: 1.5px 0; }} .tnote {{ font-size: 9.5px; margin-top: 3px; }}
  table.all {{ font-size: 10px; }} table.all tr.grp td {{ padding-top: 5px; }} .ahead {{ padding: 5px 10px; }}
  section.day {{ break-inside: auto; page-break-inside: auto; }} section.zones {{ break-after: page; page-break-after: always; }}
  section.month {{ break-after: page; page-break-after: always; }} }}
</style>
</head>
<body>
<main>
<header>
  <div><div class="wordmark">Asia-Pacific Spot Price <span>Daily</span></div><div class="date">{html.escape(WDAYS[Dd.weekday()])} {Dd.day} {MONTHS[Dd.month - 1]} {Dd.year} · each market's local delivery day · {len(L)} price zones, {n_ctry} countries · published {WDAYS[pub.weekday()][:3]} {pub.day} {MONS[pub.month - 1]}</div></div>
  <div class="actions"><a href="{pdf_name}?v={stamp}">Download PDF</a><a href="../">All issues</a><a href="../../daily/">European Spot Price Daily</a></div>
</header>
{('<div class="status">' + html.escape('. '.join(stat)) + '.</div>') if stat else ''}

<section class="key"><h2>Key findings</h2><ul class="find">{li(key)}</ul></section>

<section class="day"><h2>The day <small>{nice_day(D, True)}, €/MWh</small></h2>
<p class="cmp">Japan: JEPX day-ahead auction. Australia, New Zealand and Singapore: real-time prices. Each market's own local day; changes are against the day before, in euro at this day's exchange rate.</p>
{day_map}
<div class="grid">
{table(cheap, "Cheapest")}
{table(dear, "Most expensive")}
{table(ups + downs, "Biggest changes from the day before", fmt=lambda z, v: signed(v))}
</div>
<ul class="find" style="margin-top:12px">{li(rest)}</ul>
{ahead_html}
</section>

<section class="zones"><h2>Every zone <small>{nice_day(D, True)}</small></h2>
{all_zones_table(D, E, prev, R)}
{('<p class="note">No price for ' + ', '.join(name(z) for z in missing) + ' on this day.</p>') if missing else ''}
</section>

<section class="month"><h2>{MONTHS[Dd.month - 1]} so far <small>1–{Dd.day} {MONTHS[Dd.month - 1]}, average €/MWh</small></h2>
<p class="cmp">Changes are against the whole of {MONTHS[lm_end.month - 1]} (1–{lm_end.day} {MONS[lm_end.month - 1]} {lm_end.year}). Both periods in euro at the {nice_day(D, True)} exchange rate, so changes show prices, not currencies.</p>
{mon_map}
<div class="grid">
{table(sorted(monv.items(), key=lambda kv: kv[1])[:8], "Cheapest", extra=star(mon_part))}
{table(sorted(monv.items(), key=lambda kv: -kv[1])[:8], "Most expensive", extra=star(mon_part))}
{table(sorted(vs_m.items(), key=lambda kv: -abs(kv[1]))[:8], "Change against " + MONTHS[lm_end.month - 1], fmt=lambda z, v: signed(v))}
</div>
<ul class="find" style="margin-top:12px">{li(mf)}</ul>
</section>

<section><h2>{Dd.year} so far <small>1 Jan–{nice_day(D)}, average €/MWh</small></h2>
<p class="cmp">Changes are against the whole of {Dd.year - 1}, the previous full year. Both periods in euro at the {nice_day(D, True)} exchange rate.</p>
{yr_map}
<div class="grid">
{table(sorted(yrv.items(), key=lambda kv: kv[1])[:8], "Cheapest", extra=star(yr_part))}
{table(sorted(yrv.items(), key=lambda kv: -kv[1])[:8], "Most expensive", extra=star(yr_part))}
{table(sorted(vs_y.items(), key=lambda kv: -abs(kv[1]))[:8], "Change against " + str(Dd.year - 1), fmt=lambda z, v: signed(v))}
</div>
<ul class="find" style="margin-top:12px">{li(yf)}</ul>
</section>

<footer>
<p><b>Method.</b> A day's price is the simple average of all its market intervals over the market's local calendar day: JEPX 48 half-hours (Japan time);
NEM regional reference price, 288 five-minute intervals (market time, AEST, UTC+10; an interval belongs to the day it starts in); WEM Reference Trading Price, 48 half-hours (Perth time);
New Zealand final or interim energy prices at Otahuhu (OTA2201) and Benmore (BEN2201), every trading period of the New Zealand day; Singapore's USEP, 48 half-hours; India's IEX day-ahead market clearing price, 96 fifteen-minute blocks (India time); Guangdong (China): the exchange's generator-side day-ahead weighted average for the day, with its hourly high and low; South Korea: KPX's system marginal price (SMP), 24 hours (Korea time), mainland and Jeju, simple average of the hours; Malaysia: Single Buyer's system marginal price (SMP) for Peninsular Malaysia, 48 half-hours (forecast SMP until the actual is published); Philippines: IEMOP's load-weighted average price (LWAP) for Luzon, Visayas, Mindanao and the whole system, 288 five-minute intervals (Philippine time), original until the final is published. India, Guangdong, South Korea, Malaysia and the Philippines are not on the map yet.
Otherwise a day counts only when every interval has a price. Euro values use the ECB euro reference rate, the latest on or before the day. Month and year figures average the daily prices
in local currency and convert both periods at the issue day's rate; an asterisk marks an average on fewer than 90% of the period's days. NEM average: simple mean of its five regions. New Zealand average: the mean of every node's trading-period prices for the day, the national figure the Electricity Authority quotes in its monitoring reports.
Japan's map areas are groups of prefectures (approximate: Shizuoka is drawn as Chubu, Fukui as Hokuriku); Western Australia is coloured as a whole though the WEM serves its south-west.
Findings are generated by fixed rules from the same data.</p>
<p><b>Sources.</b> Japan: Japan Electric Power Exchange (JEPX), spot market data. Australia: AEMO, aggregated price and demand data (NEM) and Reference Trading Price (WEM), used under AEMO's copyright permissions.
New Zealand: www.emi.ea.govt.nz provided by the Electricity Authority (New Zealand), CC BY 4.0. Singapore: Energy Market Company (EMC), NEMS prices. India: data courtesy of Indian Energy Exchange (IEX), day-ahead market. China: Guangdong Power Exchange (广东电力交易中心) daily figures, compiled by the MEVR x Benmo Energy dashboard (mevr.com.cn/gd). South Korea: Korea Power Exchange (KPX), SMP from EPSIS (epsis.kpx.or.kr) and kpx.or.kr. Malaysia: Single Buyer, system marginal price (singlebuyer.com.my), for information. Philippines: Independent Electricity Market Operator of the Philippines (IEMOP), load-weighted average prices (iemop.ph).
Exchange rates: European Central Bank. Maps: Natural Earth; Singapore's outline from geoBoundaries (URA Master Plan 2014, data.gov.sg, ODbL).</p>
</footer>
</main>
<script>
function fitLabels() {{
  document.querySelectorAll('svg.map').forEach(svg => {{
    const w = svg.getBoundingClientRect().width || 860, u = svg.viewBox.baseVal.width / w, small = w < 560;
    svg.classList.toggle('small', small);
    svg.querySelectorAll('g.lab').forEach(g => {{ g.setAttribute('font-size', ((small ? 9 : 11) * u).toFixed(2)); g.querySelector('.pr').setAttribute('dy', small ? '.33em' : '.86em'); }});
    // boxes keep their size relative to the map below ~860 px, so they never crowd each other on mid-size screens
    const bu = Math.min(u, svg.viewBox.baseVal.width / 860);
    svg.querySelectorAll('g.box').forEach(g => g.setAttribute('font-size', (13 * bu).toFixed(2)));
  }});
}}
fitLabels(); addEventListener('resize', fitLabels); addEventListener('beforeprint', fitLabels);
</script>
</body>
</html>
"""
    target = os.path.join(out_dir, D)
    os.makedirs(target, exist_ok=True)
    page = os.path.join(target, "index.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"wrote {page} ({len(doc) // 1024} KB)")
    if pdf:
        chrome = next((c for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser") if shutil.which(c)), None)
        if not chrome:
            raise SystemExit("No Chrome found for the PDF.")
        out = os.path.join(target, pdf_name)
        for mh in (92, 86, 80, 74):
            with tempfile.TemporaryDirectory() as tmp:
                copy = os.path.join(tmp, "issue.html")
                with open(copy, "w", encoding="utf-8") as f:
                    f.write(doc.replace("</head>", f"<style>@media print {{ .map {{ max-height: {mh}mm !important; }} }}</style>\n</head>", 1))
                subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", f"--user-data-dir={tmp}/profile", "--no-pdf-header-footer",
                                "--virtual-time-budget=8000", "--window-size=900,1200", f"--print-to-pdf={out}", "file://" + copy],
                               check=True, capture_output=True, timeout=180)
            with open(out, "rb") as f:
                pages = len(re.findall(rb"/Type\s*/Page(?![s\w])", f.read()))
            if pages <= 4:
                break
        print(f"wrote {out} ({os.path.getsize(out) // 1024} KB, {pages} pages, map {mh} mm)")
    meta = dict(date=D, zones=len(L), countries=n_ctry, status=status, pdf=pdf_name if pdf else None,
                headline=key[0] if key else "", built=datetime.now(ZoneInfo("Europe/Helsinki")).isoformat(timespec="minutes"))
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    return True


def write_archive(out_dir):
    """The archive page: every issue, newest first, with its first finding and links to the page and the PDF."""
    issues = []
    for d in sorted(os.listdir(out_dir), reverse=True) if os.path.isdir(out_dir) else []:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or not os.path.exists(os.path.join(out_dir, d, "index.html")):
            continue
        meta = {}
        mp = os.path.join(out_dir, d, "issue.json")
        if os.path.exists(mp):
            with open(mp, encoding="utf-8") as f:
                meta = json.load(f)
        issues.append((d, meta))

    def when(d, short_=False):
        x = date.fromisoformat(d)
        return (f"{WDAYS[x.weekday()][:3]} {x.day} {MONS[x.month - 1]} {x.year}" if short_ else f"{WDAYS[x.weekday()]} {x.day} {MONTHS[x.month - 1]} {x.year}")

    def links(d, meta):
        pdf = meta.get("pdf")
        v = re.sub(r"\D", "", meta.get("built", ""))[:12]
        q = f"?v={v}" if v else ""
        return (f'<a href="{d}/{q}">Read</a>' + (f'<a href="{d}/{html.escape(pdf)}{q}">PDF</a>'
                if pdf and os.path.exists(os.path.join(out_dir, d, pdf)) else ""))

    body = []
    if issues:
        d, meta = issues[0]
        body.append(f'<section class="latest"><div class="lbl">Latest issue · delivery day</div><div class="when">{when(d)}</div>'
                    f'<p>{html.escape(meta.get("headline", ""))}</p><div class="links">{links(d, meta)}</div></section>')
        month, rows = None, []
        for d, meta in issues:
            if d[:7] != month:
                if rows:
                    rows.append("</ul>")
                x = date.fromisoformat(d)
                rows.append(f"<h2>{MONTHS[x.month - 1]} {x.year}</h2><ul>")
                month = d[:7]
            rows.append(f'<li><span class="d">{when(d, True)}</span><span class="h">{html.escape(meta.get("headline", ""))}</span>'
                        f'<span class="links">{links(d, meta)}</span></li>')
        rows.append("</ul>")
        body.append('<section class="all">' + "".join(rows) + "</section>")
    else:
        body.append("<section><p>No issues yet.</p></section>")
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Asia-Pacific Spot Price Daily · All issues</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@800&family=Instrument+Sans:wght@400;600;700&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
:root {{ --ink:#0f1722; --ink-2:#3b4653; --muted:#7b8694; --line:#dde3e9; --bg:#edf0f3; --surface:#fff; --accent:#c2410c;
  --f-display:"Big Shoulders Display","Arial Narrow",Impact,sans-serif; --f-body:"Instrument Sans","Segoe UI",system-ui,sans-serif;
  --f-mono:"JetBrains Mono",ui-monospace,Consolas,monospace; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 var(--f-body); }}
main {{ max-width: 860px; margin: 0 auto; padding: 24px 16px 48px; }}
.wordmark {{ font-family: var(--f-display); font-weight: 800; font-size: 40px; line-height: .9; text-transform: uppercase; }}
.wordmark span {{ color: var(--accent); }}
.sub {{ font-family: var(--f-mono); font-size: 14px; color: var(--ink-2); margin: 4px 0 16px; }}
.sub a {{ color: var(--accent); font-weight: 600; text-decoration: none; }}
section {{ background: var(--surface); border-radius: 14px; padding: 18px 20px; margin-bottom: 14px; box-shadow: 0 1px 2px rgba(15,23,34,.06); }}
.latest {{ background: var(--ink); color: #fff; }}
.latest .lbl {{ font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #c9d2dc; }}
.latest .when {{ font-family: var(--f-display); font-weight: 800; font-size: 28px; text-transform: uppercase; line-height: 1.1; }}
.latest p {{ margin: 6px 0 10px; color: #dde3e9; }}
.latest a {{ color: #fff; background: var(--accent); border-radius: 8px; padding: 5px 14px; margin-right: 8px; font-weight: 600; text-decoration: none; }}
h2 {{ font-family: var(--f-display); font-weight: 800; text-transform: uppercase; letter-spacing: .03em; font-size: 20px; margin: 14px 0 6px; }}
h2:first-child {{ margin-top: 0; }}
ul {{ list-style: none; margin: 0; padding: 0; }}
li {{ display: grid; grid-template-columns: 9.5em 1fr auto; gap: 4px 12px; padding: 7px 0; border-bottom: 1px solid var(--line); align-items: baseline; }}
li .d {{ font-family: var(--f-mono); font-size: 13px; font-weight: 700; }}
li .h {{ font-size: 13.5px; color: var(--ink-2); }}
.all .links a {{ color: var(--accent); font-weight: 600; text-decoration: none; margin-left: 10px; font-size: 13.5px; }}
footer {{ font-size: 12px; color: var(--muted); }} footer a {{ color: var(--muted); }}
@media (max-width: 640px) {{ li {{ grid-template-columns: 1fr auto; }} li .h {{ grid-column: 1 / -1; grid-row: 2; }} }}
</style>
</head>
<body>
<main>
<div class="wordmark">Asia-Pacific Spot Price <span>Daily</span></div>
<div class="sub">All issues · {len(issues)} so far · Japan, Australia, New Zealand, Singapore · <a href="../daily/">European edition</a></div>
{"".join(body)}
<footer><p>A new issue each morning (Helsinki time) for the previous delivery day, from JEPX, AEMO, the Electricity Authority (New Zealand, CC BY 4.0), EMC and the ECB euro reference rate.
Each issue is dated by its delivery day.</p></footer>
</main>
</body>
</html>
"""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"wrote {os.path.join(out_dir, 'index.html')} ({len(issues)} issues)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=(datetime.now(ZoneInfo("Europe/Helsinki")).date() - timedelta(days=1)).isoformat())
    ap.add_argument("--out", default=os.path.join(SITE, "apac"))
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--skip-if-done", action="store_true", help="leave an issue already built with as many zones alone")
    a = ap.parse_args()
    build(a.date, a.out, a.pdf, a.skip_if_done)
    write_archive(a.out)


if __name__ == "__main__":
    main()

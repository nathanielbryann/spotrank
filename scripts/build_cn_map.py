"""Build site/data/cn_map.json: SVG outlines of China for the China tariffs map (one-off; rerun only to change shapes).

Shapes: ECharts 4.9 map data (npm package echarts@4.9.0, map/json/china.json for provinces and
map/json/province/*.json for cities), decoded, simplified and projected to a fixed SVG frame. Provinces whose tariffs
are set for parts of the province are drawn by city, each city tagged with the tariff regions that cover it, in order of
preference (the page takes the first one that has a tariff):
  Guangdong (price areas), Inner Mongolia (Mengxi / Mengdong), Hebei (Jibei / southern Hebei), Shaanxi (Yulin / rest).

  python scripts/build_cn_map.py /path/to/echarts/package/map/json
"""
import json
import math
import os
import sys

OUT = os.path.join(os.path.dirname(__file__), "..", "site", "data", "cn_map.json")
PROV = {"河北": None, "山西": "shanxi", "内蒙古": None, "辽宁": "liaoning", "吉林": "jilin", "黑龙江": "heilongjiang",
        "江苏": "jiangsu", "浙江": "zhejiang", "安徽": "anhui", "福建": "fujian", "江西": "jiangxi", "山东": "shandong",
        "河南": "henan", "湖北": "hubei", "湖南": "hunan", "广东": None, "广西": "guangxi", "海南": "hainan",
        "四川": "sichuan", "贵州": "guizhou", "云南": "yunnan", "西藏": "", "陕西": None, "甘肃": "gansu",
        "青海": "qinghai", "宁夏": "ningxia", "新疆": "xinjiang", "北京": "beijing", "天津": "tianjin",
        "上海": "shanghai", "重庆": "chongqing", "台湾": "", "香港": "", "澳门": ""}
SPLIT = {
    "guangdong.json": {
        "广州市": ["guangdong-prd-6-cities", "guangdong-prd-5-cities"], "珠海市": ["guangdong-prd-6-cities", "guangdong-prd-5-cities"],
        "佛山市": ["guangdong-prd-6-cities", "guangdong-prd-5-cities"], "东莞市": ["guangdong-prd-6-cities", "guangdong-prd-5-cities"],
        "中山市": ["guangdong-prd-6-cities", "guangdong-prd-5-cities"],
        "江门市": ["guangdong-prd-6-cities", "guangdong-jiangmen", "guangdong-east-west-wings"],
        "惠州市": ["guangdong-huizhou"],
        "汕头市": ["guangdong-east-west-wings"], "湛江市": ["guangdong-east-west-wings"], "茂名市": ["guangdong-east-west-wings"],
        "汕尾市": ["guangdong-east-west-wings"], "阳江市": ["guangdong-east-west-wings"], "潮州市": ["guangdong-east-west-wings"],
        "揭阳市": ["guangdong-east-west-wings"],
        "韶关市": ["guangdong-north-mountains"], "梅州市": ["guangdong-north-mountains"], "河源市": ["guangdong-north-mountains"],
        "清远市": ["guangdong-north-mountains"], "云浮市": ["guangdong-north-mountains"],
        "深圳市": [], "肇庆市": []},
    "neimenggu.json": {c: ["mengxi-grid"] for c in ("呼和浩特市", "包头市", "乌海市", "鄂尔多斯市", "巴彦淖尔市", "乌兰察布市", "锡林郭勒盟", "阿拉善盟")}
                      | {c: ["mengdong-grid"] for c in ("赤峰市", "通辽市", "呼伦贝尔市", "兴安盟")},
    "hebei.json": {c: ["hebei-jibei"] for c in ("唐山市", "秦皇岛市", "保定市", "张家口市", "承德市", "廊坊市")}
                  | {c: ["hebei-south"] for c in ("石家庄市", "邯郸市", "邢台市", "沧州市", "衡水市")},
    "shanxi1.json": {c: ["shaanxi-excluding-yulin"] for c in ("西安市", "铜川市", "宝鸡市", "咸阳市", "渭南市", "延安市", "汉中市", "安康市", "商洛市")}
                    | {"榆林市": ["shaanxi-yulin"]},
}
SPLIT_PROV = {"guangdong.json": "广东", "neimenggu.json": "内蒙古", "hebei.json": "河北", "shanxi1.json": "陕西"}
# Shenzhen-Shanwei cooperation zone (深汕特别合作区), drawn as a marker: Ebei town area, Shanwei
MARKERS = [{"slug": "shenshan-cooperation-zone", "name": "深汕特别合作区", "lon": 115.13, "lat": 22.88}]
COS = math.cos(math.radians(35))
W, H = 1000, 800


def pole(pts, step=2.0):
    """Point inside the ring farthest from its edge (grid search, then a finer pass), and that distance."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    segs = list(zip(pts, pts[1:] + pts[:1]))

    def inside(x, y):
        c = False
        for (x1, y1), (x2, y2) in segs:
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c

    def dist(x, y):
        best = 1e9
        for (x1, y1), (x2, y2) in segs:
            dx, dy = x2 - x1, y2 - y1
            t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy or 1e-12)))
            best = min(best, (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2)
        return best ** 0.5

    best = (0, None)
    g = max((max(xs) - min(xs)) / 40, (max(ys) - min(ys)) / 40, 1.0)
    y = min(ys)
    while y <= max(ys):
        x = min(xs)
        while x <= max(xs):
            if inside(x, y):
                d = dist(x, y)
                if d > best[0]:
                    best = (d, (x, y))
            x += g
        y += g
    if best[1]:
        cx, cy = best[1]
        for dx in [i * g / 5 for i in range(-5, 6)]:
            for dy in [i * g / 5 for i in range(-5, 6)]:
                if inside(cx + dx, cy + dy):
                    d = dist(cx + dx, cy + dy)
                    if d > best[0]:
                        best = (d, (cx + dx, cy + dy))
    return best


def decode(coord, off, scale=1024):
    out, px, py = [], off[0], off[1]
    for i in range(0, len(coord), 2):
        x, y = ord(coord[i]) - 64, ord(coord[i + 1]) - 64
        x, y = (x >> 1) ^ (-(x & 1)), (y >> 1) ^ (-(y & 1))
        x += px; y += py; px, py = x, y
        out.append((x / scale, y / scale))
    return out


def rings(feat):
    g = feat["geometry"]
    if g["type"] == "Polygon":
        polys = [[decode(r, o) if isinstance(r, str) else r for r, o in zip(g["coordinates"], g["encodeOffsets"])]]
    else:
        polys = [[decode(r, o) if isinstance(r, str) else r for r, o in zip(p, po)]
                 for p, po in zip(g["coordinates"], g["encodeOffsets"])]
    return [r for p in polys for r in p[:1]]   # outer rings only


def simplify(pts, tol):
    """Douglas-Peucker; a closed ring is split at its farthest point from the start and each half simplified."""
    if len(pts) < 4:
        return pts
    if pts[0] == pts[-1]:
        far = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
        if 0 < far < len(pts) - 1:
            return _dp(pts[:far + 1], tol)[:-1] + _dp(pts[far:], tol)
    return _dp(pts, tol)


def _dp(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1e-12
        best, bi = 0, None
        for i in range(a + 1, b):
            d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / L
            if d > best:
                best, bi = d, i
        if bi is not None and best > tol:
            keep[bi] = True; stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def main(src):
    china = json.load(open(os.path.join(src, "china.json"), encoding="utf-8"))
    units = []
    for f in china["features"]:
        n = f["properties"]["name"]
        if n in SPLIT_PROV.values():
            continue
        units.append({"id": n, "name": n, "regions": [PROV[n]] if PROV.get(n) else [], "rings": rings(f)})
    for fn, cities in SPLIT.items():
        prov = json.load(open(os.path.join(src, "province", fn), encoding="utf-8"))
        for f in prov["features"]:
            n = f["properties"]["name"]
            units.append({"id": SPLIT_PROV[fn] + n, "name": n, "prov": SPLIT_PROV[fn], "regions": cities.get(n, []), "rings": rings(f)})
    # project: lon * cos(35°), -lat, fitted to W x H; the South China Sea islands are left out (lat < 17.5 outside Hainan)
    allp = [(x, y) for u in units for r in u["rings"] for (x, y) in r if y > 17.5]
    xs = [x * COS for x, _ in allp]; ys = [-y for _, y in allp]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    k = min((W - 20) / (maxx - minx), (H - 20) / (maxy - miny))
    P = lambda lon, lat: (round(10 + (lon * COS - minx) * k, 1), round(10 + (-lat - miny) * k, 1))   # noqa: E731
    out = []
    for u in units:
        ds, area_best, c, bb, lr, lp = [], 0, None, None, 0, None
        for r in u["rings"]:
            if max(y for _, y in r) < 17.5 and u["id"] != "海南":
                continue
            s = simplify(r, 0.02)
            if len(s) < 3:
                continue
            pts = [P(x, y) for x, y in s]
            ds.append("M" + "L".join(f"{a},{b}" for a, b in pts) + "Z")
            a2 = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))
            a = abs(a2) / 2
            if a > area_best and a2:
                area_best = a
                cx = sum((pts[i - 1][0] + pts[i][0]) * (pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1]) for i in range(len(pts))) / (3 * a2)
                cy = sum((pts[i - 1][1] + pts[i][1]) * (pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1]) for i in range(len(pts))) / (3 * a2)
                c = (round(cx, 1), round(cy, 1))
                bb = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
                lr, lp = pole(pts)
        if ds:
            out.append({k2: v for k2, v in {"id": u["id"], "name": u["name"], "prov": u.get("prov"), "regions": u["regions"],
                                             "d": "".join(ds), "c": c, "a": round(area_best), "bb": bb,
                                             "lp": [round(lp[0], 1), round(lp[1], 1)] if lp else None, "lr": round(lr, 1)}.items() if v is not None})
    marks = [dict(m, x=P(m["lon"], m["lat"])[0], y=P(m["lon"], m["lat"])[1]) for m in MARKERS]
    data = {"about": "China outlines for the tariffs map, from ECharts 4.9 map data (Apache-2.0), simplified; built by "
                     "scripts/build_cn_map.py. 'regions' lists the tariff regions covering each shape, preferred first.",
            "w": W, "h": H, "units": out, "markers": marks}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(out)} shapes, {os.path.getsize(OUT) // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ec/package/map/json")

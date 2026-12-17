"""Build site/data/apac-map.json: simplified SVG paths for the Asia-Pacific maps (Market data page and daily issue).

Seven maps, each with its own projection and scale (the markets are thousands of km apart), shown as a grid of six panels:
- IN: India, one all-India price (IEX). Neighbours grey.
- CN: southern China, only Guangdong (CN-GD) priced; the rest of China, Hong Kong, Taiwan and Vietnam grey.
- JPKR: Japan's nine JEPX price areas (groups of prefectures, an approximation: Shizuoka, split between Tokyo and
  Chubu at the Fuji River, is drawn as Chubu; Fukui as Hokuriku; Mie and Gifu as Chubu; Okinawa, outside JEPX, is left
  out) and South Korea: the mainland (KR) and Jeju (KR-JJ).
- MY: Peninsular Malaysia (MY); Sabah and Sarawak aren't in the market. SG is drawn as a zoomed inset on this panel.
- SG: Singapore, with Johor (Malaysia) and the Riau Islands (Indonesia) grey.
- PH: the Philippines' three WESM regions, Luzon, Visayas and Mindanao, as groups of provinces by administrative region
  (approximate: MIMAROPA, including Mindoro and Palawan, is drawn with Luzon; provinces with no region by latitude).
- AUNZ: the five NEM regions (the ACT drawn with NSW), Western Australia (the WEM serves its south-west; the whole state
  is coloured) and New Zealand's two islands (the reference nodes, Otahuhu and Benmore). The Northern Territory is grey.

Each zone has a label anchor (x, y: pole of inaccessibility of its largest part) and, where the zones are crowded, a label
position away from it (lx, ly), joined to the anchor by a leader line. Units are the panel's viewBox.

Shapes: Natural Earth 1:10m admin-1 (states, provinces, prefectures) and admin-0 countries, public domain.
Singapore's own outline (Natural Earth's has only 40 points) comes from geoBoundaries (gbOpen SGP ADM0, from the
Urban Redevelopment Authority's Master Plan 2014 subzones on data.gov.sg; ODbL 1.0).
Run once; the output is static:
    curl -L -o /tmp/ne/ne_10m_admin_1_states_provinces.geojson \
      https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson
    curl -L -o /tmp/ne/ne_10m_admin_0_countries.geojson \
      https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson
    curl -L -o /tmp/ne/geoBoundaries-SGP-ADM0.geojson \
      https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/SGP/ADM0/geoBoundaries-SGP-ADM0.geojson
    pip install "geopandas==0.14.4" pyogrio shapely pyproj
    python scripts/build_apac_map.py --ne /tmp/ne
"""
import argparse
import json
import os

import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.ops import polylabel, unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data", "apac-map.json")

JP_AREAS = {
    "JP-HKD": ["01"],
    "JP-THK": ["02", "03", "04", "05", "06", "07", "15"],
    "JP-TKY": ["08", "09", "10", "11", "12", "13", "14", "19"],
    "JP-CHB": ["20", "21", "22", "23", "24"],
    "JP-HKR": ["16", "17", "18"],
    "JP-KNS": ["25", "26", "27", "28", "29", "30"],
    "JP-CGK": ["31", "32", "33", "34", "35"],
    "JP-SKK": ["36", "37", "38", "39"],
    "JP-KYS": ["40", "41", "42", "43", "44", "45", "46"],
}
AU_STATES = {"AU-QLD": ["AU-QLD"], "AU-NSW": ["AU-NSW", "AU-ACT", "AU-X02~"], "AU-VIC": ["AU-VIC"],
             "AU-SA": ["AU-SA"], "AU-TAS": ["AU-TAS"], "AU-WA": ["AU-WA"]}
PANELS = {
    #        bbox (lon0, lat0, lon1, lat1), projection centre, width, simplify (m), smallest polygon kept (km²), tighten to zones
    "IN":   ((67.0, 6.0, 98.5, 37.5), (22.0, 80.0), 300, 6000, 400, True),
    "CN":   ((105.5, 18.0, 121.5, 29.0), (23.5, 113.5), 330, 1500, 40, False),
    "JPKR": ((124.0, 30.9, 146.0, 45.6), (38.0, 135.0), 600, 900, 15, True),
    "MY":   ((99.4, 0.9, 105.0, 6.9), (4.0, 102.0), 250, 600, 20, True),
    "SG":   ((103.57, 1.15, 104.10, 1.50), (1.33, 103.83), 300, 35, 0.4, True),
    "PH":   ((116.8, 4.4, 127.0, 19.0), (12.5, 122.0), 270, 1000, 25, True),
    "AUNZ": ((112.5, -47.6, 179.0, -10.4), (-30.0, 146.0), 600, 6000, 300, True),
}
CONTEXT = {"IN": ["PAK", "NPL", "BTN", "BGD", "LKA", "CHN", "MMR", "AFG"], "CN": ["CHN", "TWN", "VNM", "LAO", "HKG", "MAC"],
           "JPKR": ["PRK", "CHN", "RUS"], "MY": ["THA", "IDN", "SGP"], "SG": ["MYS", "IDN"], "PH": [], "AUNZ": ["PNG", "IDN", "TLS"]}
# label positions away from the zone, as offsets from its anchor in panel units (crowded areas only)
LABEL_OFF = {"KR-JJ": (-30, 22), "JP-HKR": (-45, -55), "JP-CGK": (-28, -62), "JP-KYS": (-62, 8), "JP-CHB": (72, 58),
             "JP-KNS": (62, 80), "JP-SKK": (12, 55), "JP-TKY": (45, 12),
             "AU-TAS": (55, 22), "AU-VIC": (-45, 45), "NZ-NI": (-12, -48), "NZ-SI": (-58, 18)}
PH_LUZON = {"National Capital Region", "Cordillera Administrative Region (CAR)", "Ilocos (Region I)", "Cagayan Valley (Region II)",
            "Central Luzon (Region III)", "CALABARZON (Region IV-A)", "MIMAROPA (Region IV-B)", "Bicol (Region V)"}
PH_VISAYAS = {"Western Visayas (Region VI)", "Central Visayas (Region VII)", "Eastern Visayas (Region VIII)"}


def fmt(v):
    return f"{v:.1f}"


def path_d(geom, tf):
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    out = []
    for p in polys:
        for ring in [p.exterior] + list(p.interiors):
            pts = [tf(x, y) for x, y in ring.coords]
            out.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts[:-1]) + "Z")
    return "".join(out)


def clean(geom, min_area_m2):
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    keep = [p for p in polys if p.area >= min_area_m2]
    if not keep:
        keep = [max(polys, key=lambda p: p.area)]
    return MultiPolygon(keep) if len(keep) > 1 else keep[0]


def zones_for(key, a1, a0, ne):
    """{zone id: geometry} and [(name, geometry)] grey context drawn under them, both in lon/lat."""
    ctry = lambda c: unary_union(list(a0[a0.ADM0_A3 == c].geometry))   # noqa: E731
    zones, ctx = {}, []
    if key == "IN":
        zones["IN"] = ctry("IND")
    elif key == "CN":
        cn = a1[a1.adm0_a3 == "CHN"]
        zones["CN-GD"] = unary_union(list(cn[cn.iso_3166_2 == "CN-GD"].geometry))
    elif key == "JPKR":
        jp = a1[a1.adm0_a3 == "JPN"].copy()
        jp["code"] = jp.iso_3166_2.str[3:]
        for zid, codes in JP_AREAS.items():
            zones[zid] = unary_union(list(jp[jp.code.isin(codes)].geometry))
        kr = a1[a1.adm0_a3 == "KOR"]
        zones["KR"] = unary_union(list(kr[kr.iso_3166_2 != "KR-49"].geometry))
        zones["KR-JJ"] = unary_union(list(kr[kr.iso_3166_2 == "KR-49"].geometry))
    elif key == "MY":
        my = a1[a1.adm0_a3 == "MYS"]
        zones["MY"] = unary_union(list(my[~my.iso_3166_2.isin(["MY-12", "MY-13", "MY-15"])].geometry))
    elif key == "SG":
        gb = os.path.join(ne, "geoBoundaries-SGP-ADM0.geojson")
        src = gpd.read_file(gb).geometry if os.path.exists(gb) else a0[a0.ADM0_A3 == "SGP"].geometry
        zones["SG"] = unary_union(list(src))
    elif key == "PH":
        ph = a1[a1.adm0_a3 == "PHL"].copy()

        def grp(r):
            if r.region in PH_LUZON:
                return "PH-LUZ"
            if r.region in PH_VISAYAS:
                return "PH-VIS"
            if isinstance(r.region, str):
                return "PH-MIN"
            c = r.geometry.centroid
            return "PH-LUZ" if c.y > 12.6 else ("PH-VIS" if c.y > 9.9 else "PH-MIN")
        ph["z"] = ph.apply(grp, axis=1)
        for z in ("PH-LUZ", "PH-VIS", "PH-MIN"):
            zones[z] = unary_union(list(ph[ph.z == z].geometry))
    elif key == "AUNZ":
        au = a1[a1.adm0_a3 == "AUS"]
        for zid, codes in AU_STATES.items():
            zones[zid] = unary_union(list(au[au.iso_3166_2.isin(codes) & (au.name != "Lord Howe Island")].geometry))
        ctx.append(("Northern Territory", unary_union(list(au[au.iso_3166_2 == "AU-NT"].geometry))))
        nz = ctry("NZL").intersection(box(165, -48, 179, -34))
        polys = sorted(nz.geoms, key=lambda p: -p.area)
        ni, si = (polys[0], polys[1]) if polys[0].centroid.y > polys[1].centroid.y else (polys[1], polys[0])
        north, south = [ni], [si]
        for p in polys[2:]:   # small islands go with the nearer main island
            (north if p.distance(ni) < p.distance(si) else south).append(p)
        zones["NZ-NI"], zones["NZ-SI"] = unary_union(north), unary_union(south)
    for c in CONTEXT[key]:
        ctx.append((c, ctry(c)))
    return zones, ctx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ne", default="/tmp/ne", help="folder with the Natural Earth GeoJSON files")
    a = ap.parse_args()
    a1 = gpd.read_file(os.path.join(a.ne, "ne_10m_admin_1_states_provinces.geojson"),
                       columns=["iso_3166_2", "name", "adm0_a3", "region"])
    a0 = gpd.read_file(os.path.join(a.ne, "ne_10m_admin_0_countries.geojson"), columns=["ADM0_A3", "NAME"])
    out = {"note": ("Shapes: Natural Earth 1:10m (public domain); Singapore: geoBoundaries / URA Master Plan 2014 (ODbL 1.0). "
                    "Japan's price areas and the Philippines' regions are drawn as groups of prefectures and provinces (approximate); "
                    "WA is the whole state though the WEM serves its south-west; only Guangdong is priced in China."), "panels": {}}

    for key, (bb, (lat0, lon0), W, tol, min_km2, tight) in PANELS.items():
        crs = f"+proj=laea +lat_0={lat0} +lon_0={lon0} +datum=WGS84 +units=m +no_defs"
        clip = box(*bb)
        zones, ctx = zones_for(key, a1, a0, a.ne)
        # clip, project, simplify
        zs = gpd.GeoSeries([g.intersection(clip) for g in zones.values()], index=list(zones), crs="EPSG:4326").to_crs(crs)
        cs = gpd.GeoSeries([g.intersection(clip) for _, g in ctx], index=[n for n, _ in ctx], crs="EPSG:4326").to_crs(crs)
        frame = gpd.GeoSeries([clip], crs="EPSG:4326").to_crs(crs).iloc[0]
        x0, y0, x1, y1 = frame.bounds
        if tight:   # tighten to the coloured zones, with a margin
            zb = unary_union(list(zs)).bounds
            m = (0.12 if key == "SG" else 0.06) * max(zb[2] - zb[0], zb[3] - zb[1])
            x0, y0, x1, y1 = max(x0, zb[0] - m), max(y0, zb[1] - m), min(x1, zb[2] + m), min(y1, zb[3] + m)
        sc = W / (x1 - x0)
        H = round((y1 - y0) * sc)
        tf = lambda x, y: ((x - x0) * sc, (y1 - y) * sc)   # noqa: E731
        view = box(x0, y0, x1, y1)
        panel = {"viewBox": [0, 0, W, H], "zones": {}, "context": []}
        for zid, g in zs.items():
            g = clean(g.simplify(tol, preserve_topology=True).intersection(view), min_km2 * 1e6)
            big = max(g.geoms, key=lambda p: p.area) if isinstance(g, MultiPolygon) else g
            lp = polylabel(big, tolerance=tol)
            lx, ly = tf(lp.x, lp.y)
            z = {"d": path_d(g, tf), "x": round(lx, 1), "y": round(ly, 1)}
            if zid in LABEL_OFF:
                z["lx"], z["ly"] = round(lx + LABEL_OFF[zid][0], 1), round(ly + LABEL_OFF[zid][1], 1)
            panel["zones"][zid] = z
        for name, g in cs.items():
            g = g.intersection(view)
            if g.is_empty:
                continue
            g = g.simplify(tol, preserve_topology=True)
            if g.is_empty:
                continue
            if not isinstance(g, (Polygon, MultiPolygon)):
                g = MultiPolygon([p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)])
            if g.is_empty or g.area < min_km2 * 1e6 / 50:
                continue
            panel["context"].append({"id": name, "d": path_d(g, tf)})
        out["panels"][key] = panel
        print(key, panel["viewBox"], {z: (v["x"], v["y"]) for z, v in panel["zones"].items()},
              sum(len(v["d"]) for v in panel["zones"].values()) // 1024, "KB")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()

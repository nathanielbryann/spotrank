"""Build site/data/apac-map.json: simplified SVG paths for the Asia-Pacific Spot Price Daily's maps.

Four panels, each with its own projection and scale (the markets are thousands of km apart):
- JP: Japan's nine JEPX price areas, drawn as groups of prefectures (an approximation: Shizuoka, split
  between Tokyo and Chubu at the Fuji River, is drawn as Chubu; Fukui as Hokuriku; Mie and Gifu as Chubu).
  Okinawa (outside JEPX) is left out. South Korea is grey context.
- AU: the five NEM regions (the ACT drawn with NSW) and Western Australia (the WEM serves its south-west;
  the whole state is coloured). The Northern Territory (no spot market) is grey.
- NZ: the North Island and the South Island (the two reference nodes, Otahuhu and Benmore).
- SG: Singapore, with Johor (Malaysia) and the Riau Islands (Indonesia) grey.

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
    #      bbox (lon0, lat0, lon1, lat1), projection centre, width, simplify (m), smallest polygon kept (km²)
    "JP": ((128.4, 30.9, 146.0, 45.6), (38.0, 137.5), 600, 900, 25),
    "AU": ((112.5, -44.0, 154.0, -10.4), (-27.0, 134.0), 600, 6000, 400),
    "NZ": ((166.2, -47.4, 178.8, -34.3), (-41.0, 172.5), 300, 1200, 30),
    "SG": ((103.57, 1.15, 104.10, 1.50), (1.33, 103.83), 300, 35, 0.4),
}
CONTEXT = {"JP": ["KOR", "PRK"], "AU": ["PNG", "IDN", "TLS"], "NZ": [], "SG": ["MYS", "IDN"]}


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ne", default="/tmp/ne", help="folder with the Natural Earth GeoJSON files")
    a = ap.parse_args()
    a1 = gpd.read_file(os.path.join(a.ne, "ne_10m_admin_1_states_provinces.geojson"),
                       columns=["iso_3166_2", "name", "adm0_a3"])
    a0 = gpd.read_file(os.path.join(a.ne, "ne_10m_admin_0_countries.geojson"), columns=["ADM0_A3", "NAME"])
    out = {"note": ("Shapes: Natural Earth 1:10m (public domain); Singapore: geoBoundaries / URA Master Plan 2014 (ODbL 1.0). "
                    "Japan's price areas are drawn as groups of prefectures (approximate); WA is the whole state though "
                    "the WEM serves its south-west."), "panels": {}}

    for key, (bb, (lat0, lon0), W, tol, min_km2) in PANELS.items():
        crs = f"+proj=laea +lat_0={lat0} +lon_0={lon0} +datum=WGS84 +units=m +no_defs"
        clip = box(*bb)
        zones, ctx = {}, []
        if key == "JP":
            jp = a1[a1.adm0_a3 == "JPN"].copy()
            jp["code"] = jp.iso_3166_2.str[3:]
            for zid, codes in JP_AREAS.items():
                zones[zid] = unary_union(list(jp[jp.code.isin(codes)].geometry))
        elif key == "AU":
            au = a1[a1.adm0_a3 == "AUS"]
            for zid, codes in AU_STATES.items():
                zones[zid] = unary_union(list(au[au.iso_3166_2.isin(codes) & (au.name != "Lord Howe Island")].geometry))
            ctx.append(("Northern Territory", unary_union(list(au[au.iso_3166_2 == "AU-NT"].geometry))))
        elif key == "NZ":
            nz = unary_union(list(a0[a0.ADM0_A3 == "NZL"].geometry)).intersection(clip)
            polys = sorted(nz.geoms, key=lambda p: -p.area)
            ni, si = (polys[0], polys[1]) if polys[0].centroid.y > polys[1].centroid.y else (polys[1], polys[0])
            north, south = [ni], [si]
            for p in polys[2:]:   # small islands go with the nearer main island
                (north if p.distance(ni) < p.distance(si) else south).append(p)
            zones["NZ-NI"], zones["NZ-SI"] = unary_union(north), unary_union(south)
        elif key == "SG":
            gb = os.path.join(a.ne, "geoBoundaries-SGP-ADM0.geojson")
            src = gpd.read_file(gb).geometry if os.path.exists(gb) else a0[a0.ADM0_A3 == "SGP"].geometry
            zones["SG"] = unary_union(list(src))
        for c in CONTEXT[key]:
            g = unary_union(list(a0[a0.ADM0_A3 == c].geometry))
            ctx.append((c, g))
        # clip, project, simplify
        zs = gpd.GeoSeries([g.intersection(clip) for g in zones.values()], index=list(zones), crs="EPSG:4326").to_crs(crs)
        cs = gpd.GeoSeries([g.intersection(clip) for _, g in ctx], index=[n for n, _ in ctx], crs="EPSG:4326").to_crs(crs)
        frame = gpd.GeoSeries([clip], crs="EPSG:4326").to_crs(crs).iloc[0]
        x0, y0, x1, y1 = frame.bounds
        # tighten to the coloured zones, with a margin
        zb = unary_union(list(zs)).bounds
        m = (0.12 if key == "SG" else 0.04) * max(zb[2] - zb[0], zb[3] - zb[1])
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
            panel["zones"][zid] = {"d": path_d(g, tf), "x": round(lx, 1), "y": round(ly, 1)}
        for name, g in cs.items():
            g = g.intersection(view)
            if g.is_empty:
                continue
            g = g.simplify(tol, preserve_topology=True)
            if g.is_empty or g.area < min_km2 * 1e6:
                continue
            if not isinstance(g, (Polygon, MultiPolygon)):
                g = MultiPolygon([p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)])
            panel["context"].append({"id": name, "d": path_d(g, tf)})
        out["panels"][key] = panel
        print(key, panel["viewBox"], {z: (v["x"], v["y"]) for z, v in panel["zones"].items()},
              sum(len(v["d"]) for v in panel["zones"].values()) // 1024, "KB")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()

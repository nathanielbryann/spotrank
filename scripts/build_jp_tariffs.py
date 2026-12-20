"""Build site/data/jp_tariffs.json for the Japan tariffs view (site/jp-tariffs.js).

Input: scripts/jp_tariffs_src.json, TEPCO Energy Partner's standard high-voltage and extra-high-voltage menu (Basic
plan) in its nine areas: the rate tables (basic charge yen/kW a month, energy charge yen/kWh), each month's fuel cost
adjustment and market price adjustment (four time bands), the government's price support and the renewable energy
surcharge. tepco.co.jp answers 403 to GitHub's servers, so the source file is kept up to date by hand from TEPCO EP's
public pages (see the README, "Japan tariffs"); this script only adds the ECB's JPY per EUR month by month, from the
daily rates kept in site/data/apac_prices.json, and copies the rest.

    python scripts/build_jp_tariffs.py
"""
import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "jp_tariffs_src.json")
SITE = os.path.join(HERE, "..", "site", "data")


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    fx = defaultdict(list)
    try:
        for d, r in (json.load(open(os.path.join(SITE, "apac_prices.json"), encoding="utf-8")).get("fx") or {}).items():
            if r.get("JPY"):
                fx[d[:7]].append(r["JPY"])
    except (OSError, ValueError) as e:
        print("no JPY rates:", e)
    src["fx"] = {"about": "ECB euro reference rate, JPY per EUR, monthly average of working days.",
                 "months": {m: round(sum(v) / len(v), 4) for m, v in sorted(fx.items()) if m >= "2025-01"}}
    with open(os.path.join(SITE, "jp_tariffs.json"), "w", encoding="utf-8") as f:
        json.dump(src, f, ensure_ascii=False, separators=(",", ":"))
    print(f"jp_tariffs.json: {len(src['months'])} months ({min(src['months'])} to {max(src['months'])}), "
          f"{len(src['fx']['months'])} months of JPY rates")


if __name__ == "__main__":
    main()

"""Write site/data/apac_china_fx.json: the ECB's monthly average CNY per EUR.

The China prices themselves are kept by hand (README: China); this only adds the exchange rates the page needs to
show them in euro. Runs in the daily workflow; a failure leaves the file as it was.
"""
import csv
import io
import json
import os
import urllib.request

OUT = os.path.join(os.path.dirname(__file__), "..", "site", "data", "apac_china_fx.json")
URL = "https://data-api.ecb.europa.eu/service/data/EXR/M.CNY.EUR.SP00.A?startPeriod=2024-01&format=csvdata"


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "spotrank (github.com/nathanielbryann/spotrank)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        rows = list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))
    fx = {}
    for row in rows:
        try:
            fx[row["TIME_PERIOD"]] = round(float(row["OBS_VALUE"]), 4)
        except (KeyError, ValueError):
            pass
    if not fx:
        raise SystemExit("ECB: no CNY rates")
    data = {"about": "ECB euro reference rate, monthly average, CNY per EUR, for the China prices (apac_china.json). "
                     "Months without a rate yet use the latest one. Written by scripts/fetch_cny.py.",
            "source": "https://data.ecb.europa.eu/data/datasets/EXR/EXR.M.CNY.EUR.SP00.A",
            "fx": dict(sorted(fx.items()))}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"CNY: {len(fx)} months, {min(fx)} to {max(fx)}")


if __name__ == "__main__":
    main()

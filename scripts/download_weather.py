"""Download real hourly weather for a city from the Open-Meteo historical archive (free, no API key).

Usage (from the project folder):
    .venv/bin/python scripts/download_weather.py                     # Damascus, 2022-2024
    .venv/bin/python scripts/download_weather.py --start 2023-01-01 --end 2023-12-31 --out data/weather/x.csv

Columns written (local time, Asia/Damascus):
    time, ghi_wm2 (sun on flat ground), gti_wm2 (sun on panels tilted 30° to the south),
    temp_c (air temperature), cloud_pct (cloud cover)
Hourly radiation values are the average over the hour *before* each timestamp.
Data: Open-Meteo.com, licence CC BY 4.0.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
DAMASCUS = {"latitude": 33.51, "longitude": 36.29}
HOURLY = {
    "shortwave_radiation": "ghi_wm2",
    "global_tilted_irradiance": "gti_wm2",
    "temperature_2m": "temp_c",
    "cloud_cover": "cloud_pct",
}


def fetch(lat: float, lon: float, start: str, end: str, tilt: float, azimuth: float) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "hourly": ",".join(HOURLY),
        "timezone": "Asia/Damascus",
        "tilt": tilt,
        "azimuth": azimuth,  # 0 = facing south in Open-Meteo
    }
    url = f"{ARCHIVE_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "tawfeer-simulator/0.1"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lat", type=float, default=DAMASCUS["latitude"])
    p.add_argument("--lon", type=float, default=DAMASCUS["longitude"])
    p.add_argument("--start", default="2022-01-01")
    p.add_argument("--end", default="2024-12-31")
    p.add_argument("--tilt", type=float, default=30.0, help="panel tilt in degrees (30 is typical in Damascus)")
    p.add_argument("--azimuth", type=float, default=0.0, help="0 = south")
    p.add_argument("--out", default="data/weather/damascus_2022_2024.csv")
    args = p.parse_args(argv)

    data = fetch(args.lat, args.lon, args.start, args.end, args.tilt, args.azimuth)
    hourly = data.get("hourly")
    if not hourly or "time" not in hourly:
        print(f"Unexpected answer from Open-Meteo: {str(data)[:300]}", file=sys.stderr)
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time", *HOURLY.values()])
        for i, t in enumerate(hourly["time"]):
            w.writerow([t.replace("T", " "), *(hourly.get(k, [None] * len(hourly["time"]))[i] for k in HOURLY)])
    print(f"Saved {len(hourly['time'])} hours to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

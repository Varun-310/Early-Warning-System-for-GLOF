"""ERA5 weather via Open-Meteo (no key).

1. Hourly record at the monitored lake: drives the sensor simulator.
2. 31-day windows before every dated outburst in High Mountain Asia, and the
   same calendar window at the same place in other years (case-crossover).
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
API = "https://archive-api.open-meteo.com/v1/archive"
DAILY = "temperature_2m_mean,temperature_2m_max,precipitation_sum,snowfall_sum"


def call(**q):
    url = API + "?" + urllib.parse.urlencode(q, safe=",")
    for attempt in range(8):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(20 * (attempt + 1))
        except OSError:
            time.sleep(3)
    raise RuntimeError("weather service kept refusing: " + url)


def hourly(lat, lon, y0, y1, path):
    if path.exists():
        return
    frames = []
    for y in range(y0, y1 + 1):
        h = call(latitude=lat, longitude=lon, start_date=f"{y}-01-01", end_date=f"{y}-12-31", timezone="UTC",
                 hourly="temperature_2m,precipitation,relative_humidity_2m,snowfall")["hourly"]
        frames.append(pd.DataFrame(h))
    pd.concat(frames).to_csv(path, index=False)
    print("hourly", path.name, flush=True)


def events():
    """Dated outbursts in High Mountain Asia since 1950 from both databases, de-duplicated."""
    a = pd.read_csv(RAW / "hmaglofdb" / "HMAGLOFDB.csv", encoding="latin1")
    a = a.dropna(subset=["Year_exact", "Month", "Day"])
    rows = [dict(src="HMAGLOFDB", lat=r.Lat_lake, lon=r.Lon_lake, type=str(r.Lake_type), name=str(r.Lake_name),
                 day=(int(r.Year_exact), int(r.Month), int(r.Day))) for r in a.itertuples()]
    book = pd.read_excel(RAW / "glofdb" / "glofdatabase_v4-2.ods", engine="odf", sheet_name=None)
    for sheet, b in book.items():
        if not re.search(r"_1[345]_", sheet):
            continue
        for r in b.itertuples():
            d = pd.to_datetime(r.Date, errors="coerce")
            lat, lon = (pd.to_numeric(v, errors="coerce") for v in (r.Latitude, r.Longitude))
            if pd.notna(d) and pd.notna(lat) and pd.notna(lon):
                rows.append(dict(src="GLOFDB", lat=lat, lon=lon, type=str(r.Lake_type), name=str(r.Lake),
                                 day=(d.year, d.month, d.day)))
    out = []
    for r in rows:
        try:
            r["day"] = date(*r["day"])
        except ValueError:
            continue
        if not 1950 <= r["day"].year <= 2024:
            continue
        if any(abs((o["day"] - r["day"]).days) <= 3 and abs(o["lat"] - r["lat"]) < .15 and abs(o["lon"] - r["lon"]) < .15 for o in out):
            continue
        out.append(r)
    return pd.DataFrame(out)


def window(job):
    i, lat, lon, day, label, year = job
    end = day - timedelta(days=0)
    d = call(latitude=round(lat, 3), longitude=round(lon, 3), start_date=str(end - timedelta(days=30)),
             end_date=str(end), daily=DAILY, timezone="UTC", models="era5")["daily"]
    return dict(event=i, label=label, year=year, lat=lat, lon=lon, end=str(end),
                **{k: d[k] for k in DAILY.split(",")})


def main():
    hourly(27.912, 88.196, 2012, 2025, RAW / "weather_south_lhonak_hourly.csv")
    ev = events()
    ev.to_csv(RAW / "events_dated.csv", index=False)
    print("dated events", len(ev), ev.src.value_counts().to_dict(), ev.type.value_counts().head(8).to_dict(), flush=True)
    path = RAW / "weather_windows.jsonl"
    done = {(d["event"], d["year"]) for d in map(json.loads, path.open())} if path.exists() else set()
    rng = np.random.default_rng(3)
    jobs = []
    for i, r in ev.iterrows():
        years = [y for y in range(r.day.year - 8, r.day.year + 9) if y != r.day.year and 1945 <= y <= 2024]
        for y in [r.day.year] + sorted(rng.choice(years, 6, replace=False).tolist()):
            d = r.day.replace(year=int(y), day=min(r.day.day, 28) if r.day.month == 2 else r.day.day)
            if (i, int(y)) not in done:
                jobs.append((i, float(r.lat), float(r.lon), d, int(y == r.day.year), int(y)))
    print("windows to fetch", len(jobs), flush=True)
    with ThreadPoolExecutor(4) as pool, path.open("a") as f:
        for k, row in enumerate(pool.map(window, jobs), 1):
            f.write(json.dumps(row) + "\n")
            f.flush()
            if k % 200 == 0:
                print(k, flush=True)
    print("finished")


if __name__ == "__main__":
    sys.exit(main())

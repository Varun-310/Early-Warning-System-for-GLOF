"""SAR sequences before real outbursts, and quiet periods at the same lakes.

Each sample is a reference day with the last 4 Sentinel-1 passes (one orbit) up to
that day. Positive: an outburst was recorded within 14 days after the last pass.
Quiet: no recorded outburst at that place from 20 days before to 45 days after.
"""
import re
import sys
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from sources import grid, read_dem, read_s1, search

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "cache" / "events20"
SIZE, RES, PASSES = 160, 20.0, 4
PER_PLACE, QUIET = 5, 2


def load_events():
    book = pd.read_excel(RAW / "glofdb" / "glofdatabase_v4-2.ods", engine="odf", sheet_name=None)
    rows = []
    for sheet, d in book.items():
        if not re.search(r"RGI60_", sheet):
            continue
        for r in d.itertuples():
            when, lo, hi = (pd.to_datetime(v, errors="coerce") for v in (r.Date, r.Date_Min, r.Date_Max))
            if pd.isna(when) and pd.notna(lo) and pd.notna(hi) and 0 <= (hi - lo).days <= 10:
                when = lo
            lat, lon = pd.to_numeric(r.Latitude, errors="coerce"), pd.to_numeric(r.Longitude, errors="coerce")
            if pd.notna(when) and pd.notna(lat) and pd.notna(lon) and when >= pd.Timestamp("2015-04-01"):
                rows.append((lat, lon, when, str(r.Lake), str(r.Lake_type), sheet))
    a = pd.read_csv(RAW / "hmaglofdb" / "HMAGLOFDB.csv", encoding="latin1").dropna(subset=["Year_exact", "Month", "Day"])
    for r in a[a.Year_exact >= 2015].itertuples():
        when = pd.to_datetime(f"{int(r.Year_exact)}-{int(r.Month)}-{int(r.Day)}", errors="coerce")
        if pd.notna(when) and when >= pd.Timestamp("2015-04-01"):
            rows.append((r.Lat_lake, r.Lon_lake, when, str(r.Lake_name), str(r.Lake_type), "HMA"))
    ev = pd.DataFrame(rows, columns="lat lon when name type region".split())
    place = np.full(len(ev), -1)
    for i in range(len(ev)):
        if place[i] < 0:
            near = (abs(ev.lat - ev.lat[i]) < 0.03) & (abs(ev.lon - ev.lon[i]) < 0.03 / np.cos(np.radians(ev.lat[i])))
            place[near & (place < 0)] = i
    ev["place"] = place
    ev = ev.sort_values("when")
    keep, last = [], {}
    for i, r in ev.iterrows():
        if r.place not in last or (r.when - last[r.place]).days > 5:
            keep.append(i)
        last[r.place] = r.when
    return ev.loc[keep].reset_index(drop=True)


def plan(ev, rng):
    jobs = []
    for place, g in ev.groupby("place"):
        lat, lon = g.lat.iloc[0], g.lon.iloc[0]
        chosen = g.sample(min(PER_PLACE, len(g)), random_state=int(place))
        for r in chosen.itertuples():
            jobs.append((place, lat, lon, r.when, 1, r.name, r.type, r.region))
        made = 0
        for _ in range(200):
            if made >= QUIET * len(chosen):
                break
            base = g.when.iloc[rng.integers(len(g))]
            day = base.replace(year=int(rng.integers(2016, 2026)), day=min(base.day, 28)) + timedelta(days=int(rng.integers(-45, 46)))
            gap = (g.when - day).dt.days
            if ((gap > -20) & (gap < 45)).any() or day < pd.Timestamp("2015-06-01"):
                continue
            jobs.append((place, lat, lon, day, 0, g.name.iloc[0] if False else str(g["name"].iloc[0]), g.type.iloc[0], g.region.iloc[0]))
            made += 1
    return jobs


def build(job):
    place, lat, lon, day, label, name, typ, region = job
    path = OUT / f"{place}_{day:%Y%m%d}_{label}.npz"
    if path.exists():
        return "cached"
    items = [f for f in search("sentinel-1-rtc", lon, lat, f"{day - timedelta(days=75):%Y-%m-%d}",
                               f"{day - timedelta(days=1):%Y-%m-%d}") if {"vv", "vh"} <= f["assets"].keys()]
    when = {f["id"]: datetime.fromisoformat(f["properties"]["datetime"][:19]) for f in items}
    best = None
    for orbit in {f["properties"]["sat:relative_orbit"] for f in items}:
        run, seen = [], set()
        for f in sorted((f for f in items if f["properties"]["sat:relative_orbit"] == orbit), key=lambda f: when[f["id"]], reverse=True):
            d = when[f["id"]].date()
            if d not in seen:
                seen.add(d)
                run.append(f)
        run = run[:PASSES]
        age = (day - when[run[0]["id"]]).days
        if len(run) >= 3 and age <= 14 and (best is None or (len(run), -age) > best[0]):
            best = ((len(run), -age), run)
    if best is None:
        return "no recent passes"
    run = best[1][::-1]
    crs, tf = grid(lon, lat, SIZE, RES)
    stack = np.full((PASSES, 2, SIZE, SIZE), np.nan, "float32")
    for i, f in enumerate(run, start=PASSES - len(run)):
        for j, pol in enumerate(("vv", "vh")):
            stack[i, j] = read_s1(f["assets"][pol]["href"], crs, tf, SIZE)
    if np.isfinite(stack[-1]).mean() < 0.6:
        return "poor coverage"
    age = [(day - when[f["id"]]).total_seconds() / 86400 for f in run]
    np.savez_compressed(path, s1=stack, dem=read_dem(lon, lat, crs, tf, SIZE), label=label, place=place, lat=lat, lon=lon,
                        day=str(day.date()), age=[np.nan] * (PASSES - len(run)) + age, name=name, type=typ, region=region)
    return "ok"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ev = load_events()
    jobs = plan(ev, np.random.default_rng(11))
    print(len(ev), "events at", ev.place.nunique(), "places ->", Counter(j[4] for j in jobs), flush=True)
    order = np.random.default_rng(1).permutation(len(jobs))
    tally = Counter()
    with ThreadPoolExecutor(24) as pool:
        futs = [pool.submit(build, jobs[i]) for i in order]
        for k, f in enumerate(as_completed(futs), 1):
            try:
                tally[f.result()] += 1
            except Exception as e:
                tally["error"] += 1
                print(repr(e)[:160], file=sys.stderr, flush=True)
            if k % 20 == 0:
                print(k, dict(tally), flush=True)
    print("finished", dict(tally))


if __name__ == "__main__":
    main()

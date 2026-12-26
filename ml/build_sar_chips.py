"""Water-extent chips for the SAR feature extractor (an input to the outburst model).

 Sentinel-1 RTC (3 dates, VV+VH, 20 m) + Copernicus DEM + mapped lake outlines.

Labels come from the 2022-24 median lake inventory, so radar is taken from the
same window (July-October 2023). Chips are resumable, one .npz each.
"""
import argparse
import hashlib
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import geopandas as gpd
import numpy as np
from rasterio.features import rasterize

from sources import grid, read_dem, read_s1, search

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "cache" / "chips20"
INV = ROOT / "data" / "raw" / "hma_lakes" / "Glacial_lakes_2022_2024_median.shp"
SIZE, DATES, RES = 256, 3, 20.0
HOLDOUT = [(27.91, 88.20), (27.90, 86.92), (27.86, 86.48), (28.49, 84.49),
           (27.80, 87.10), (28.10, 90.26), (32.52, 77.22), (27.97, 88.62)]


def split_of(lat, lon):
    """Whole 1-degree cells go to one split; cells of monitored lakes are always test."""
    cell = (int(lat // 1), int(lon // 1))
    if cell in {(int(a // 1), int(b // 1)) for a, b in HOLDOUT}:
        return "test"
    h = int(hashlib.md5(str(cell).encode()).hexdigest(), 16) % 100
    return "train" if h < 70 else "val" if h < 82 else "test"


def pick(lakes, n, rng):
    big = lakes[lakes.Area >= 20_000].copy()
    big["cell"] = [(int(a), int(b)) for a, b in zip(big.Latitude, big.Longitude)]
    big["key"] = rng.random(len(big)) ** (1 / np.sqrt(big.Area / 1e5))
    big["rank"] = big.sort_values("key", ascending=False).groupby("cell").cumcount()
    return big.sort_values(["rank", "key"], ascending=[True, False]).head(n)


def build(row, lakes, seed):
    path = OUT / f"{row.ID}.npz"
    if path.exists():
        return "cached"
    rng = np.random.default_rng(seed)
    shift = 0.010 if seed % 7 else 0.05       # one in seven looks at terrain away from the lake
    lat, lon = row.Latitude + rng.uniform(-shift, shift), row.Longitude + rng.uniform(-shift, shift)
    crs, tf = grid(lon, lat, SIZE, RES)
    items = [f for f in search("sentinel-1-rtc", lon, lat, "2023-07-01", "2023-10-15")
             if {"vv", "vh"} <= f["assets"].keys()]
    if not items:
        return "no scenes"
    orbit = Counter(f["properties"]["sat:relative_orbit"] for f in items).most_common(1)[0][0]
    items = [f for f in items if f["properties"]["sat:relative_orbit"] == orbit]
    items = [items[i] for i in np.linspace(0, len(items) - 1, min(DATES, len(items))).round().astype(int)]
    stack = np.full((DATES, 2, SIZE, SIZE), np.nan, "float32")
    for i, f in enumerate(items):
        for j, pol in enumerate(("vv", "vh")):
            stack[i, j] = read_s1(f["assets"][pol]["href"], crs, tf, SIZE)
    if np.isfinite(stack[0]).mean() < 0.6:
        return "poor coverage"
    dem = read_dem(lon, lat, crs, tf, SIZE)
    near = lakes.cx[lon - 0.04:lon + 0.04, lat - 0.04:lat + 0.04].to_crs(crs)
    label = rasterize(near.geometry, (SIZE, SIZE), transform=tf, dtype="uint8") if len(near) \
        else np.zeros((SIZE, SIZE), "uint8")
    np.savez_compressed(path, s1=stack, dem=dem, label=label, lat=lat, lon=lon,
                        split=split_of(lat, lon), scenes=[f["id"] for f in items])
    return "ok"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=170)
    p.add_argument("--workers", type=int, default=20)
    a = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    lakes = gpd.read_file(INV)
    lakes.sindex
    rows = pick(lakes, a.n, np.random.default_rng(7))
    print("picked", len(rows), "lakes;", Counter(split_of(r.Latitude, r.Longitude) for r in rows.itertuples()), flush=True)
    tally = Counter()
    with ThreadPoolExecutor(a.workers) as pool:
        futs = {pool.submit(build, r, lakes, i): r.ID for i, r in enumerate(rows.itertuples())}
        for k, f in enumerate(as_completed(futs), 1):
            try:
                tally[f.result()] += 1
            except Exception as e:
                tally["error"] += 1
                print(futs[f], repr(e)[:160], file=sys.stderr, flush=True)
            if k % 10 == 0:
                print(k, dict(tally), flush=True)
    print("finished", dict(tally))


if __name__ == "__main__":
    main()

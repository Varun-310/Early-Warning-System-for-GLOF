"""Catalogue of monitored lakes: outline, river route to the plains, settlements, contours."""
import heapq
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from brim.flood import lake_volume, route  # noqa: E402
from train_susceptibility import CACHE, tile  # noqa: E402

OUT = ROOT / "Backend/data/lakes"
LAKES = [  # id, name, region, country, lat, lon, tiles to load (south, north, west, east)
    ("south-lhonak", "South Lhonak", "Sikkim", "India", 27.9124, 88.1951, (27, 27, 88, 88)),
    ("shako-cho", "Shako Cho", "Sikkim", "India", 27.9751, 88.6164, (27, 27, 88, 88)),
    ("gepang-gath", "Gepang Gath", "Himachal Pradesh", "India", 32.5250, 77.2204, (32, 32, 76, 77)),
    ("imja", "Imja Tsho", "Koshi", "Nepal", 27.8982, 86.9263, (27, 27, 86, 86)),
    ("lower-barun", "Lower Barun", "Koshi", "Nepal", 27.7978, 87.0920, (27, 27, 87, 87)),
    ("tsho-rolpa", "Tsho Rolpa", "Bagmati", "Nepal", 27.8608, 86.4767, (27, 27, 85, 86)),
    ("thulagi", "Thulagi", "Gandaki", "Nepal", 28.4882, 84.4860, (27, 28, 84, 84)),
    ("thorthormi", "Thorthormi", "Lunana", "Bhutan", 28.1073, 90.2474, (27, 28, 89, 90)),
]


def mosaic(s, n, w, e):
    rows = []
    for lat in range(n, s - 1, -1):
        parts = [tile(lat, lon) for lon in range(w, e + 1)]
        rows.append(np.hstack([p[0] for p in parts]))
        if lat == n:
            tf = parts[0][1]
    return np.vstack(rows), tf


def pool(a, k):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    return a[:h, :w].reshape(h // k, k, w // k, k).min((1, 3))


def trace(dem, start):
    """Priority-flood from the map edge; following parents downhill gives the river route."""
    h, w = dem.shape
    parent = np.full(h * w, -1, "int64")
    seen = np.zeros(h * w, bool)
    z = dem.ravel()
    heap = [(float(z[i]), i) for i in {*range(w), *range((h - 1) * w, h * w), *range(0, h * w, w), *range(w - 1, h * w, w)}]
    for _, i in heap:
        seen[i] = True
    heapq.heapify(heap)
    goal = start[0] * w + start[1]
    while heap:
        e, i = heapq.heappop(heap)
        if i == goal:
            break
        r, c = divmod(i, w)
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            a, b = r + dr, c + dc
            if 0 <= a < h and 0 <= b < w:
                j = a * w + b
                if not seen[j]:
                    seen[j] = True
                    parent[j] = i
                    heapq.heappush(heap, (max(e, float(z[j])), j))
    path, i = [], goal
    while i != -1:
        path.append(divmod(i, w))
        i = parent[i]
    return np.array(path)


def towns(path):
    pts = path[:: max(1, len(path) // 60)]
    line = ",".join(f"{la:.4f},{lo:.4f}" for lo, la in pts)
    q = f'[out:json][timeout:50];node(around:900,{line})["place"~"^(city|town|village|hamlet)$"]["name"];out body;'
    for url in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter") * 2:
        try:
            req = urllib.request.Request(url, urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "glof-research-script"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)["elements"]
        except OSError as e:
            print("  overpass", e, flush=True)
            time.sleep(5)
    return []


def contours(dem, tf, interval):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from shapely.geometry import LineString
    z = gaussian_filter(dem, 1.3)
    lv = np.arange(np.ceil(z.min() / interval) * interval, z.max(), interval)
    cs = plt.contour(z, levels=lv)
    out = []
    for level, segs in zip(cs.levels, cs.allsegs):
        lines = []
        for s in segs:
            if len(s) > 14:
                x, y = tf * (s[:, 0] + .5, s[:, 1] + .5)
                g = LineString(np.c_[x, y]).simplify(abs(tf.a) * .6)
                lines.append(np.round(np.array(g.coords), 4).tolist())
        if lines:
            out.append(dict(m=int(level), lines=lines))
    plt.close("all")
    return out


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    old = gpd.read_file(ROOT / "data/raw/hma_lakes/Glacial_lakes_2016_2017_median.shp")
    new = gpd.read_file(ROOT / "data/raw/hma_lakes/Glacial_lakes_2022_2024_median.shp")
    for key, name, region, country, lat, lon, (s, n, w, e) in LAKES:
        if (OUT / f"{key}.json").exists():
            continue
        full, ftf = mosaic(s, n, w, e)
        dem, tf = pool(full, 3), ftf * Affine.scale(3)
        near = lambda g: g.iloc[((g.Latitude - lat) ** 2 + (g.Longitude - lon) ** 2).argmin()]
        a, b = near(old), near(new)
        lake = rasterize([a.geometry], dem.shape, transform=tf, all_touched=True).astype(bool)
        cells = np.argwhere(lake)
        cells = cells[np.argsort(dem[lake])]
        p = trace(dem, tuple(cells[0]))
        lonlat = np.c_[tf.c + (p[:, 1] + .5) * tf.a, tf.f + (p[:, 0] + .5) * tf.e]
        d = np.hypot(np.diff(lonlat[:, 0]) * 111.32 * np.cos(np.radians(lat)), np.diff(lonlat[:, 1]) * 110.57)
        km = np.r_[0, np.cumsum(d)]
        el = np.minimum.accumulate(dem[p[:, 0], p[:, 1]])
        keep = km <= 130
        g = np.linspace(0, km[keep][-1], 220)
        path = np.c_[np.interp(g, km, lonlat[:, 0]), np.interp(g, km, lonlat[:, 1])]
        elev = np.interp(g, km, el)
        r = route(g, elev, b.Area)
        places = []
        for t in towns(path):
            q = np.hypot((path[:, 0] - t["lon"]) * np.cos(np.radians(lat)), path[:, 1] - t["lat"]) * 111
            i = int(q.argmin())
            tags = t["tags"]
            places.append(dict(name=tags.get("name:en") or tags["name"], kind=tags["place"], lat=t["lat"], lon=t["lon"], km=round(float(g[i]), 1),
                               elev=round(float(elev[i])), off_km=round(float(q[i]), 2), population=int(tags["population"]) if tags.get("population", "").isdigit() else None))
        places.sort(key=lambda t: t["km"])
        pad = .06
        x0, x1 = path[:, 0].min() - pad, path[:, 0].max() + pad
        y0, y1 = path[:, 1].min() - pad, path[:, 1].max() + pad
        c0, r1 = (int(v) for v in ~tf * (x0, y0))
        c1, r0 = (int(v) for v in ~tf * (x1, y1))
        r0, c0 = max(r0, 0), max(c0, 0)
        view = dem[r0:r1, c0:c1]
        ltf = ftf * Affine.translation(*(int(v) - o for v, o in zip(~ftf * (lon, lat), (70, 70))))
        lc, lr = (int(v) for v in ~ftf * (lon, lat))
        local = full[max(lr - 70, 0):lr + 70, max(lc - 70, 0):lc + 70]
        ltf = ftf * Affine.translation(max(lc - 70, 0), max(lr - 70, 0))
        ring = lambda geom: np.round(np.array(max(getattr(geom, "geoms", [geom]), key=lambda q: q.area).simplify(.00012).exterior.coords)[:, :2], 5).tolist()
        doc = dict(id=key, name=name, region=region, country=country, lat=lat, lon=lon, elevation=round(float(np.median(dem[lake]))),
                   area_2016_m2=round(float(a.Area)), area_2023_m2=round(float(b.Area)), volume_m3=round(lake_volume(b.Area)),
                   outline_2016=ring(a.geometry), outline_2023=ring(b.geometry),
                   path=[[round(float(x), 5), round(float(y), 5), round(float(k), 2), round(float(z), 1)] for (x, y), k, z in zip(path, g, elev)],
                   places=places, bounds=[round(v, 4) for v in (x0, y0, x1, y1)],
                   contours=contours(view, tf * Affine.translation(c0, r0), 500), local_contours=contours(local, ltf, 100),
                   local_bounds=[round(v, 5) for v in (ltf.c, ltf.f + ltf.e * local.shape[0], ltf.c + ltf.a * local.shape[1], ltf.f)])
        (OUT / f"{key}.json").write_text(json.dumps(doc, separators=(",", ":")))
        print(name, f"{b.Area / 1e6:.2f} km2, route {g[-1]:.0f} km, peak {r['peak_m3s']:.0f} m3/s;", len(places), "places;", (OUT / f"{key}.json").stat().st_size // 1024, "KB", flush=True)
        for t in places[:60:5]:
            print("   ", t["name"], t["km"], "km", round(float(np.interp(t["km"], g, r["minutes"]))), "min", flush=True)


if __name__ == "__main__":
    main()

"""3D scene data for every lake: real terrain, real satellite colour, station positions, river line.

Terrain comes from the Copernicus tiles that build_lakes.py cached; colour from Sentinel-2.
Writes Backend/data/scene/<lake>.json, .bin (near, uint16), -far.bin (whole river) and .jpg.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject, transform
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from build_lakes import LAKES, OUT as LAKE_DIR, mosaic, trace  # noqa: E402
from sources import GDAL, grid, search, token  # noqa: E402

OUT = ROOT / "Backend/data/scene"
N, RES = 256, 36.0          # 9.2 km square around the lake
FAR = 320


def pack(z):
    lo, hi = float(z.min()), float(z.max())
    return np.round((z - lo) / (hi - lo) * 65535).astype("<u2").tobytes(), round(lo, 1), round(hi, 1)


def terrain(key, tiles):
    lake = json.loads((LAKE_DIR / f"{key}.json").read_text(encoding="utf-8"))
    full, ftf = mosaic(*tiles)
    crs, tf = grid(lake["lon"], lake["lat"], N, RES)
    z = np.zeros((N, N), "float32")
    reproject(full, z, src_transform=ftf, src_crs="EPSG:4326", dst_transform=tf, dst_crs=crs, resampling=Resampling.cubic)
    ring = np.array(lake["outline_2023"])
    xs, ys = transform("EPSG:4326", crs, ring[:, 0], ring[:, 1])
    poly = Polygon(np.c_[xs, ys]).buffer(0)
    poly = max(getattr(poly, "geoms", [poly]), key=lambda g: g.area)
    mask = rasterize([poly], (N, N), transform=tf, all_touched=True).astype(bool)
    rim = distance_transform_edt(~mask)
    level = float(np.percentile(z[(rim > 0) & (rim < 3)], 12))
    flat = z.copy()
    flat[mask] = level - 1
    cells = np.argwhere(mask)
    line = trace(flat, tuple(cells[np.argmin(z[mask])]))
    leave = int(np.flatnonzero(mask[line[:, 0], line[:, 1]])[-1])
    river = line[leave:]
    # The lake bed is not in any open data set: a smooth bowl stands in for it.
    depth = np.minimum(distance_transform_edt(mask) * 14, 110)
    z = np.where(mask, level - 8 - depth, np.maximum(z, np.where(rim < 3, level + 2, -1e9)))
    for i, (r, c) in enumerate(river[:4]):
        z[r, c] = min(z[r, c], level - 1)
    z = np.where(mask, z, gaussian_filter(z, .5))
    half = N * RES / 2
    cx, cy = tf.c + half, tf.f - half
    local = lambda r, c: [round(float((c + .5) * RES - half), 1), round(float((r + .5) * RES - half), 1)]
    inner = distance_transform_edt(mask)
    to_out = np.hypot(*(np.indices(mask.shape) - river[0][:, None, None]))
    span = to_out[mask].max()
    b = np.unravel_index(np.argmax(np.where(mask, inner - 6 * np.abs(to_out / span - .35), -1e9)), mask.shape)
    # The dam station stands on the moraine beside the outlet, the outlet station on the bank below it.
    near = (rim > 1.5) & (rim < 7) & (np.hypot(*(np.indices(mask.shape) - river[0][:, None, None])) > 4)
    d = np.unravel_index(np.argmin(np.where(near, to_out, 1e9)), mask.shape)
    down = river[min(len(river) - 1, 14)]
    raw, lo, hi = pack(z)
    (OUT / f"{key}.bin").write_bytes(raw)

    x0, y0, x1, y1 = lake["bounds"]
    kx = np.cos(np.radians((y0 + y1) / 2))
    w_km, h_km = (x1 - x0) * 111.32 * kx, (y1 - y0) * 110.57
    s = max(w_km, h_km)
    w, h = max(40, round(FAR * w_km / s)), max(40, round(FAR * h_km / s))
    farz = np.zeros((h, w), "float32")
    reproject(full, farz, src_transform=ftf, src_crs="EPSG:4326", dst_transform=Affine((x1 - x0) / w, 0, x0, 0, -(y1 - y0) / h, y1), dst_crs="EPSG:4326", resampling=Resampling.average)
    farz[farz <= 0] = farz[farz > 0].min()
    raw, flo, fhi = pack(farz)
    (OUT / f"{key}-far.bin").write_bytes(raw)
    meta = dict(id=key, n=N, res=RES, min=lo, max=hi, level=round(level, 1), sar_m=3200,
                outline=[[round(x - cx, 1), round(cy - y, 1)] for x, y in poly.simplify(8).exterior.coords],
                river=[local(r, c) + [round(float(z[r, c]), 1)] for r, c in river], buoy=local(*b), dam=local(*d), outlet=local(*down),
                far=dict(w=w, h=h, w_km=round(w_km, 1), h_km=round(h_km, 1), min=flo, max=fhi, bounds=lake["bounds"]))
    (OUT / f"{key}.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(key, "level", round(level), "river cells", len(river), "buoy", meta["buoy"], "far", w, h, flush=True)


def colour(key):
    path = OUT / f"{key}.jpg"
    if path.exists():
        return
    lake = json.loads((LAKE_DIR / f"{key}.json").read_text(encoding="utf-8"))
    crs, tf = grid(lake["lon"], lake["lat"], 920, 10.0)
    found = []
    for year in (2025, 2024, 2023):
        found += search("sentinel-2-l2a", lake["lon"], lake["lat"], f"{year}-09-25", f"{year}-11-25", 60, {"eo:cloud_cover": {"lt": 12}})
    found.sort(key=lambda f: f["properties"]["eo:cloud_cover"])
    best = None
    for f in found[:4]:
        with rasterio.Env(**GDAL), rasterio.open(f"/vsicurl/{f['assets']['visual']['href']}?{token('sentinel-2-l2a')}") as src, \
                rasterio.vrt.WarpedVRT(src, crs=crs, transform=tf, width=920, height=920, resampling=Resampling.bilinear) as v:
            a = v.read([1, 2, 3])
        gaps = float((a.sum(0) == 0).mean())
        white = float((a.min(0) > 245).mean())
        score = gaps * 5 + white
        if best is None or score < best[0]:
            best = (score, a, f["properties"]["datetime"][:10])
        if gaps < .001 and white < .25:
            break
    cv2.imwrite(str(path), np.dstack([best[1][2], best[1][1], best[1][0]]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    meta = json.loads((OUT / f"{key}.json").read_text())
    meta["image_day"] = best[2]
    (OUT / f"{key}.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(key, "image", best[2], round(best[0], 3), flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for q in LAKES:
        if "--colour" not in sys.argv:
            terrain(q[0], q[6])
    if "--terrain" not in sys.argv:
        for q in LAKES:
            try:
                colour(q[0])
            except Exception as e:
                print("failed", q[0], repr(e)[:200], flush=True)

"""Susceptibility model: which kinds of lakes have produced outbursts before?

Positives: mapped lakes within 400 m of a recorded moraine/bedrock/supraglacial outburst.
Comparison: other lakes in the same 1-degree terrain tiles. Cross-validated by tile.
Terrain comes from Copernicus GLO-30 (read at 60 m).
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import rasterio.errors
import xgboost as xgb
from rasterio.features import rasterize
from scipy.ndimage import binary_dilation

from metrics import auprc, auroc, boot_auc, platt
from sources import GDAL, token

ROOT = Path(__file__).resolve().parents[1]
RAW, CACHE = ROOT / "data/raw", ROOT / "data/cache/dem60"
F = ["log_area", "elevation", "elongation", "relief_above", "slope_mean", "slope_max", "steep_share", "drop_below", "neighbours_5km"]


def tile(lat, lon):
    """One 1-degree Copernicus tile at half resolution, cached."""
    path = CACHE / f"{lat}_{lon}.npz"
    if not path.exists():
        ns, ew = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}", f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
        name = f"Copernicus_DSM_COG_10_{ns}_00_{ew}_00_DEM"
        url = f"https://elevationeuwest.blob.core.windows.net/copernicus-dem/COP30_hh/{name}.tif"
        for attempt in range(6):            # the connection drops now and then
            try:
                with rasterio.Env(**GDAL), rasterio.open(f"/vsicurl/{url}?{token('cop-dem-glo-30')}") as s:
                    h, w = s.height // 2, s.width // 2
                    a = s.read(1, out_shape=(h, w)).astype("float32")
                    t = s.transform * s.transform.scale(s.width / w, s.height / h)
                break
            except rasterio.errors.RasterioIOError:
                if attempt == 5:
                    raise
                time.sleep(3 * (attempt + 1))
        np.savez_compressed(path, a=a, t=np.array(t)[:6])
    z = np.load(path)
    return z["a"], rasterio.Affine(*z["t"])


def describe(dem, tf, geom, lat):
    mx, my = abs(tf.a) * 111320 * np.cos(np.radians(lat)), abs(tf.e) * 110574
    c = geom.centroid
    col, row = ~tf * (c.x, c.y)
    half = 40
    r0, c0 = int(row) - half, int(col) - half
    if r0 < 0 or c0 < 0 or r0 + 2 * half > dem.shape[0] or c0 + 2 * half > dem.shape[1]:
        return None
    a = dem[r0:r0 + 2 * half, c0:c0 + 2 * half]
    lake = rasterize([geom], a.shape, transform=tf * tf.translation(c0, r0), all_touched=True, dtype="uint8").astype(bool)
    level = np.median(a[lake])
    gy, gx = np.gradient(a, my, mx)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    ring = binary_dilation(lake, iterations=16) & ~binary_dilation(lake, iterations=1)       # about 1 km around the shore
    return [a[ring].max() - level, slope[ring].mean(), np.percentile(slope[ring], 98), ((slope > 30) & (a > level + 30))[ring].mean(), level - a[ring].min()]


def load():
    lakes = gpd.read_file(RAW / "hma_lakes/Glacial_lakes_2016_2017_median.shp")
    lakes = lakes[lakes.Area >= 10_000].reset_index(drop=True)
    a = pd.read_csv(RAW / "hmaglofdb/HMAGLOFDB.csv", encoding="latin1")
    a = a[a.Lake_type.isin(["Moraine dammed", "Supraglacial", "Bedrock", "Unknown"])][["Lat_lake", "Lon_lake"]].set_axis(["lat", "lon"], axis=1)
    book = pd.read_excel(RAW / "glofdb/glofdatabase_v4-2.ods", engine="odf", sheet_name=None)
    b = pd.concat([d for s, d in book.items() if re.search(r"_1[345]_", s)])
    b = b[b.Lake_type.astype(str).str.contains("moraine|supra|bedrock", case=False)][["Latitude", "Longitude"]].set_axis(["lat", "lon"], axis=1)
    pts = pd.concat([a, b]).apply(pd.to_numeric, errors="coerce").dropna()
    pts = gpd.GeoSeries(gpd.points_from_xy(pts.lon, pts.lat), crs=4326).to_crs(8857).buffer(400)
    flat = lakes.to_crs(8857)
    lakes["y"] = 0
    lakes.loc[flat.sindex.query(pts, predicate="intersects")[1], "y"] = 1
    xy = np.c_[flat.geometry.centroid.x, flat.geometry.centroid.y]
    from scipy.spatial import cKDTree
    t = cKDTree(xy)
    lakes["neighbours_5km"] = [len(q) - 1 for q in t.query_ball_point(xy, 5000)]
    per = flat.length
    lakes["elongation"] = per / (2 * np.sqrt(np.pi * flat.area))
    lakes["log_area"] = np.log10(lakes.Area)
    return lakes


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    lakes = load()
    lakes["tile"] = list(zip(np.floor(lakes.Latitude).astype(int), np.floor(lakes.Longitude).astype(int)))
    keep = sorted(set(lakes.tile[lakes.y == 1]) | {(27, 88), (27, 86), (28, 84), (27, 87), (28, 90), (32, 77)})
    print("lakes", len(lakes), "with recorded outburst", int(lakes.y.sum()), "tiles", len(keep), flush=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda k: tile(*k), keep))
    rows = []
    for k in keep:
        dem, tf = tile(*k)
        for r in lakes[lakes.tile == k].itertuples():
            d = describe(dem, tf, r.geometry, r.Latitude)
            if d:
                rows.append([r.ID, r.Latitude, r.Longitude, r.Area, r.y, f"{k[0]}_{k[1]}", r.log_area, r.Lake_Elev if "Lake_Elev" in lakes else dem[tuple(int(v) for v in (~tf * (r.Longitude, r.Latitude))[::-1])], r.elongation, *d, r.neighbours_5km])
    T = pd.DataFrame(rows, columns=["id", "lat", "lon", "area", "y", "tile", *F])
    X, y = T[F].values.astype("float32"), T.y.values
    keys = T.tile.unique()
    np.random.default_rng(2).shuffle(keys)
    fold = T.tile.map({k: i % 6 for i, k in enumerate(keys)}).values
    par = dict(objective="binary:logistic", max_depth=3, eta=.04, subsample=.7, colsample_bytree=.6, min_child_weight=6, reg_lambda=5)
    oof = np.zeros(len(y))
    for k in range(6):
        m = xgb.train(par, xgb.DMatrix(X[fold != k], y[fold != k], feature_names=F), 160)
        oof[fold == k] = m.predict(xgb.DMatrix(X[fold == k], feature_names=F))
    rep = dict(lakes=len(y), positives=int(y.sum()), auroc=round(auroc(y, oof), 3), ci95=boot_auc(y, oof, T.tile.values), auprc=round(auprc(y, oof), 3),
               base_rate=round(float(y.mean()), 4), calibration=platt(y, oof), quantiles=np.quantile(oof, np.linspace(0, 1, 101)).round(5).tolist(),
               top_decile_share=round(float(y[oof >= np.quantile(oof, .9)].sum() / y.sum()), 3),
               note="Lake outlines date from 2016-17, so lakes that burst earlier are described after the event.")
    m = xgb.train(par, xgb.DMatrix(X, y, feature_names=F), 160)
    m.save_model(ROOT / "Backend/models/susceptibility.json")
    rep["top_features"] = [k for k, _ in sorted(m.get_score(importance_type="gain").items(), key=lambda t: -t[1])[:6]]
    (ROOT / "Backend/models/susceptibility_report.json").write_text(json.dumps(rep, indent=1))
    T["score"] = oof
    T["percentile"] = T.score.rank(pct=True).mul(100).round(1)
    T.to_csv(ROOT / "data/cache/susceptibility.csv", index=False)
    print({k: v for k, v in rep.items() if k != "quantiles"})
    export()


def export():
    """Scores of the monitored lakes (out-of-fold, so a lake never scores itself) for the app."""
    T = pd.read_csv(ROOT / "data/cache/susceptibility.csv")
    rep = json.loads((ROOT / "Backend/models/susceptibility_report.json").read_text())
    a, b = rep["calibration"]
    base = np.log(rep["base_rate"] / (1 - rep["base_rate"]))
    out = {}
    for p in sorted((ROOT / "Backend/data/lakes").glob("*.json")):
        l = json.loads(p.read_text(encoding="utf-8"))
        q = T.iloc[((T.lat - l["lat"]) ** 2 + (T.lon - l["lon"]) ** 2).argmin()]
        out[l["id"]] = dict(percentile=float(q.percentile), lift=round(float(a * np.log(q.score / (1 - q.score)) + b - base), 3), recorded=bool(q.y))
        print(l["name"], out[l["id"]])
    (ROOT / "Backend/data/susceptibility.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    import sys
    export() if "--export" in sys.argv else main()

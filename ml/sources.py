"""Windowed reads from Microsoft Planetary Computer (anonymous, open data)."""
import json
import threading
import time
import urllib.request

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform
from rasterio.windows import from_bounds

API = "https://planetarycomputer.microsoft.com/api"
GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIRANGE="YES",
            GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_HTTP_TIMEOUT="60",
            GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2", VSI_CACHE="TRUE")
_tokens, _lock = {}, threading.Lock()


def _json(url, body=None):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
                                         {"content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))


def token(collection):
    with _lock:
        tok, at = _tokens.get(collection, (None, 0))
        if time.time() - at > 1500:
            tok = _json(f"{API}/sas/v1/token/{collection}")["token"]
            _tokens[collection] = (tok, time.time())
        return tok


def search(collection, lon, lat, start, end, limit=100, query=None):
    body = {"collections": [collection], "limit": limit, "datetime": f"{start}/{end}",
            "intersects": {"type": "Point", "coordinates": [lon, lat]}}
    if query:
        body["query"] = query
    return _json(f"{API}/stac/v1/search", body)["features"]


def grid(lon, lat, size, res=10.0):
    """UTM grid of size x size pixels centred on a point: (crs, transform)."""
    zone = int((lon + 180) // 6) + 1
    crs = f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"
    (x,), (y,) = transform("EPSG:4326", crs, [lon], [lat])
    half = size * res / 2
    left, top = round((x - half) / res) * res, round((y + half) / res) * res
    return crs, from_origin(left, top, res, res)


def read(collection, href, crs, tf, size, resampling=Resampling.bilinear):
    """Read an asset onto a target grid; nodata becomes NaN."""
    with rasterio.Env(**GDAL):
        with rasterio.open(f"/vsicurl/{href}?{token(collection)}") as src:
            with WarpedVRT(src, crs=crs, transform=tf, width=size, height=size,
                           resampling=resampling) as vrt:
                a = vrt.read(1).astype("float32")
                if src.nodata is not None:
                    a[a == src.nodata] = np.nan
    return a


def read_s1(href, crs, tf, size):
    """Sentinel-1 RTC is already on a 10 m UTM grid, so read the window directly
    (from the matching overview) and only warp when the scene uses another zone."""
    with rasterio.Env(**GDAL):
        with rasterio.open(f"/vsicurl/{href}?{token('sentinel-1-rtc')}") as src:
            if src.crs == rasterio.crs.CRS.from_string(crs):
                win = from_bounds(tf.c, tf.f + tf.e * size, tf.c + tf.a * size, tf.f, src.transform)
                a = src.read(1, window=win, out_shape=(size, size), boundless=True,
                             fill_value=src.nodata, resampling=Resampling.average).astype("float32")
                a[a == src.nodata] = np.nan
                return a
    return read("sentinel-1-rtc", href, crs, tf, size, Resampling.average)


def read_dem(lon, lat, crs, tf, size):
    d = 0.06
    body = {"collections": ["cop-dem-glo-30"], "limit": 10,
            "bbox": [lon - d, lat - d, lon + d, lat + d]}
    out = np.full((size, size), np.nan, "float32")
    for f in _json(f"{API}/stac/v1/search", body)["features"]:
        a = read("cop-dem-glo-30", f["assets"]["data"]["href"], crs, tf, size)
        a[a == 0] = np.nan          # outside this tile
        out = np.where(np.isnan(out), a, out)
    return out


def to_db(power):
    return 10 * np.log10(np.clip(power, 1e-5, None))

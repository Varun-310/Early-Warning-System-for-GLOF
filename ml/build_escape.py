"""Time to safety: how long people in each settlement need to walk to high ground.

The careful case: someone standing on the river bank beside the settlement. Least-cost walk over
the Copernicus terrain (60 m cells) to the nearest ground 40 m above that bank, with Tobler's
hiking function slowed for off-path ground. Buildings, paths, night and panic are not modelled.
"""
import heapq
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from build_lakes import LAKES, OUT, mosaic  # noqa: E402

SAFE_M, OFF_PATH, REACH = 40, 0.6, 60      # metres above the river, speed factor, cells searched each way


def walk(z, start, safe_z, dx, dy):
    """Minutes and cell of the quickest walk from start to any cell at or above safe_z."""
    best, heap = {start: 0.0}, [(0.0, start)]
    while heap:
        t, (r, c) = heapq.heappop(heap)
        if t > best[(r, c)]:
            continue
        if z[r, c] >= safe_z:
            return t, (r, c)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                i, j = r + a, c + b
                if (a or b) and 0 <= i < z.shape[0] and 0 <= j < z.shape[1]:
                    d = float(np.hypot(a * dy, b * dx))
                    s = float(z[i, j] - z[r, c]) / d
                    if abs(s) > 1.2:                    # too steep to walk
                        continue
                    v = 6 * np.exp(-3.5 * abs(s + .05)) * OFF_PATH / 3.6
                    n = t + d / v / 60
                    if n < best.get((i, j), 1e9):
                        best[(i, j)] = n
                        heapq.heappush(heap, (n, (i, j)))
    return None, None


def main():
    for key, *_, tiles in LAKES:
        path = OUT / f"{key}.json"
        lake = json.loads(path.read_text(encoding="utf-8"))
        dem, tf = mosaic(*tiles)
        out = []
        line = np.array(lake["path"])
        g = np.linspace(0, len(line) - 1, 6 * len(line))
        lon, lat = np.interp(g, range(len(line)), line[:, 0]), np.interp(g, range(len(line)), line[:, 1])
        for p in lake["places"]:
            i = int(np.hypot((lon - p["lon"]) * np.cos(np.radians(p["lat"])), lat - p["lat"]).argmin())
            c, r = (int(v) for v in ~tf * (lon[i], lat[i]))
            r0, c0 = max(r - REACH, 0), max(c - REACH, 0)
            z = dem[r0:r + REACH, c0:c + REACH]
            here = (r - r0, c - c0)
            box = z[max(here[0] - 4, 0):here[0] + 5, max(here[1] - 4, 0):here[1] + 5]
            low = np.unravel_index(box.argmin(), box.shape)                     # the bank itself, within 250 m
            bank = (int(low[0]) + max(here[0] - 4, 0), int(low[1]) + max(here[1] - 4, 0))
            dx, dy = abs(tf.a) * 111320 * np.cos(np.radians(p["lat"])), abs(tf.e) * 110574
            t, cell = walk(z, bank, float(z[bank]) + SAFE_M, dx, dy)
            p.pop("above_river_m", None)
            p["walk_min"] = None if t is None else max(1, round(float(t)))
            p["safe"] = None if cell is None else [round(float(tf.c + (c0 + cell[1] + .5) * tf.a), 5), round(float(tf.f + (r0 + cell[0] + .5) * tf.e), 5)]
            out.append((p["name"], p["walk_min"]))
        path.write_text(json.dumps(lake, separators=(",", ":")))
        w = [o[1] for o in out if o[1] is not None]
        print(key, len(out), "places; median walk", round(float(np.median(w or [0])), 1), "; longest", max(w or [0]), "; no route", len(out) - len(w), out[:4], flush=True)


if __name__ == "__main__":
    main()

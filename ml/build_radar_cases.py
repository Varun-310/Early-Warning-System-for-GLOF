"""Score real radar sequences over the monitored lakes, for the Radar page and the live forecast.

`--fetch` downloads the passes; without it the cached passes are scored. The model used
for a lake never saw recorded outbursts within 30 km of it.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from brim.sar import SEQ_FEATURES, db, sequence_features  # noqa: E402
from sources import grid, read_dem, read_s1, search  # noqa: E402

CACHE, OUT = ROOT / "data/cache/cases", ROOT / "Backend/data"
SIZE, RES = 160, 20.0
SPAN = {"south-lhonak": ("2023-05-01", "2023-12-20", 20)}
DEFAULT = ("2026-06-01", "2026-10-31", 9)


def lakes():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((OUT / "lakes").glob("*.json"))]


def fetch(lake):
    path = CACHE / f"{lake['id']}.npz"
    if path.exists():
        return
    a, b, n = SPAN.get(lake["id"], DEFAULT)
    items = [f for f in search("sentinel-1-rtc", lake["lon"], lake["lat"], a, b, 250) if {"vv", "vh"} <= f["assets"].keys()]
    orbit = Counter(f["properties"]["sat:relative_orbit"] for f in items).most_common(1)[0][0]
    run = {f["properties"]["datetime"][:10]: f for f in items if f["properties"]["sat:relative_orbit"] == orbit}
    days = sorted(run)
    days = [days[i] for i in sorted(set(np.linspace(0, len(days) - 1, min(n, len(days))).round().astype(int)))]
    crs, tf = grid(lake["lon"], lake["lat"], SIZE, RES)
    stack = np.stack([[read_s1(run[d]["assets"][p]["href"], crs, tf, SIZE) for p in ("vv", "vh")] for d in days])
    np.savez_compressed(path, s1=stack, dem=read_dem(lake["lon"], lake["lat"], crs, tf, SIZE), days=days)
    print(lake["name"], len(days), "passes", days[0], days[-1], flush=True)


def score():
    from train_sar import PAR, ROUNDS, table
    from metrics import platt
    X, meta = table()
    y = np.array([m[1] for m in meta])
    at = np.array([[m[2], m[3]] for m in meta])
    rep = json.loads((ROOT / "Backend/models/sar_report.json").read_text())
    a, b = rep["calibration"]
    water = xgb.Booster()
    water.load_model(ROOT / "Backend/models/sar_water.json")
    water.set_param({"device": "cpu"})
    (OUT / "radar").mkdir(exist_ok=True)
    out = {}
    for lake in lakes():
        f = CACHE / f"{lake['id']}.npz"
        if not f.exists():
            continue
        far = np.hypot((at[:, 0] - lake["lat"]) * 111, (at[:, 1] - lake["lon"]) * 111 * np.cos(np.radians(lake["lat"]))) > 30
        m = xgb.train(PAR, xgb.DMatrix(X[far], y[far], feature_names=SEQ_FEATURES), ROUNDS)
        d = np.load(f)
        s1, dem, days = d["s1"], d["dem"], [str(v) for v in d["days"]]
        series = []
        for i in range(3, len(days)):
            x, info = sequence_features(s1[i - 3:i + 1], dem, water)
            p = float(m.predict(xgb.DMatrix(x[None], feature_names=SEQ_FEATURES))[0])
            lift = a * np.log(p / (1 - p)) + b - np.log(rep["base_odds"])
            mask = ((info["prob"][-1] > .5) & cv2.dilate(info["lake"].astype("uint8"), np.ones((7, 7))).astype(bool)).astype("uint8")
            shapes, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            v = np.uint8(np.clip((db(s1[i, 0]) + 23) / 27, 0, 1) * 255)
            img = cv2.resize(np.nan_to_num(v), (640, 640), interpolation=cv2.INTER_CUBIC)
            name = f"{lake['id']}-{days[i]}.jpg"
            cv2.imwrite(str(OUT / "radar" / name), img, [cv2.IMWRITE_JPEG_QUALITY, 86])
            area = info["area_km2"]
            series.append(dict(day=days[i], p=round(p, 4), lift=round(float(lift), 3), area_km2=round(float(area[-1]), 3),
                               area_change=round(float(area[-1] / max(area[-2], .02) - 1), 3), img=f"/radar/{name}",
                               shape=[(c[:, 0] + .5).round(1).tolist() for c in shapes if cv2.contourArea(c) > 3]))
        doc = dict(lake=lake["id"], series=series, trained_without=int((~far).sum()))
        if lake["id"] == "south-lhonak":
            doc |= dict(event="2023-10-04", event_label="Burst, 3 to 4 October 2023", focus=max(i for i, q in enumerate(series) if q["day"] < "2023-10-04"),
                        note="This is the 2023 season, when South Lhonak burst. The radar model did not see it coming: on 25 September it rated the lake below the usual odds. A frozen slope collapsed into the lake, and radar brightness eight days earlier showed no sign of it. The loss of water is clear in the next pass. The model that scored this was trained without any outburst within 30 km.")
        out[lake["id"]] = doc
        print(lake["name"], [(q["day"][5:], round(float(np.exp(q["lift"])), 2), q["area_km2"]) for q in series], flush=True)
    (OUT / "radar.json").write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    if "--fetch" in sys.argv:
        with ThreadPoolExecutor(4) as pool:
            for r in [pool.submit(fetch, l) for l in lakes()]:
                try:
                    r.result()
                except Exception as e:
                    print("failed", repr(e)[:200], flush=True)
    else:
        score()

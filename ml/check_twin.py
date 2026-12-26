"""Sanity table for the digital twin: outburst rate, warning time and peak flow per scenario."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from brim.simulator import SCENARIOS, Params, Twin  # noqa: E402

w = pd.read_csv(ROOT / "data/raw/weather_south_lhonak_hourly.csv", parse_dates=["time"])
s = w[(w.time >= "2023-06-10") & (w.time < "2023-06-28")]
rng = np.random.default_rng(0)
n, start = 1800, 6 * 24 * 6
sc = np.repeat(np.arange(9), 200)
t = Twin(Params.sample(n, rng), sc, np.full(n, start), rng)
L, Q = [], []
for k in range(6 * 24 * 16):
    r = s.iloc[k // 6]
    t.step(r.temperature_2m, r.precipitation, r.relative_humidity_2m, (k / 6) % 24)
    L.append(t.level.copy())
    Q.append(t.breach_q.copy())
L, Q = np.array(L), np.array(Q)
for i, m in enumerate(SCENARIOS):
    q = sc == i
    o = t.outburst_at[q]
    f = np.isfinite(o)
    print(f"{m:15s} outburst {100 * f.mean():3.0f}%  hours from trigger", np.percentile((o[f] - start) / 6, [10, 50, 90]).round(1) if f.any() else "-",
          " peak m3/s", np.percentile(Q[:, q].max(0)[f], [10, 50, 90]).round() if f.any() else "-", " max level", np.median(L[:, q].max(0)).round(2))

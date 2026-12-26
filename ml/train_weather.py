"""Weather trigger model: do the 30 days before real outbursts look different?

Case-crossover design. Each outburst is compared with the same place and calendar
window in six other years, so location and season cannot give the answer away.
Cross-validated by place. The score is a trigger index, not an outburst probability.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

from metrics import auroc, boot_auc, platt

ROOT = Path(__file__).resolve().parents[1]
F = ["t_1d", "t_3d", "t_7d", "t_30d", "t_trend", "t_max_7d", "thaw_14d", "p_1d", "p_3d", "p_7d", "p_30d", "p_max_7d", "rain_on_warm", "snow_30d"]


def features(r):
    t, tx, p, s = (np.array(r[k], float) for k in ("temperature_2m_mean", "temperature_2m_max", "precipitation_sum", "snowfall_sum"))
    return [np.nanmean(t[-2:]), np.nanmean(t[-3:]), np.nanmean(t[-7:]), np.nanmean(t), np.nanmean(t[-7:]) - np.nanmean(t[-21:-7]),
            np.nanmax(tx[-7:]), np.nansum(np.clip(t[-14:], 0, None)), np.nansum(p[-2:]), np.nansum(p[-3:]), np.nansum(p[-7:]), np.nansum(p),
            np.nanmax(p[-7:]), np.nansum(p[-7:] * (t[-7:] > 1)), np.nansum(s)]


def relative(X, event):
    """Express each window against the average of its own place's windows (its local normal)."""
    X = X.copy()
    for e in np.unique(event):
        m = event == e
        X[m] -= X[m].mean(0)
    return X


def main():
    rows = [json.loads(l) for l in (ROOT / "data/raw/weather_windows.jsonl").open()]
    ev = pd.read_csv(ROOT / "data/raw/events_dated.csv")
    ok = pd.Series([r["event"] for r in rows]).value_counts()
    rows = [r for r in rows if ok[r["event"]] == 7 and None not in r["temperature_2m_mean"]]
    raw = np.array([features(r) for r in rows])
    y, e = np.array([r["label"] for r in rows]), np.array([r["event"] for r in rows])
    X = relative(raw, e)
    place = np.array([f'{r["lat"]:.0f},{r["lon"]:.0f}' for r in rows])
    keys = np.unique(place)
    np.random.default_rng(0).shuffle(keys)
    fold = np.array([list(keys).index(p) % 5 for p in place]) if len(keys) < 2000 else None
    par = dict(objective="binary:logistic", max_depth=2, eta=.04, subsample=.7, colsample_bytree=.6, min_child_weight=10, reg_lambda=8)
    oof = np.zeros(len(y))
    for k in range(5):
        m = xgb.train(par, xgb.DMatrix(X[fold != k], y[fold != k], feature_names=F), 140)
        oof[fold == k] = m.predict(xgb.DMatrix(X[fold == k], feature_names=F))
    kind = [str(ev.type[i]).lower() for i in e]
    group = np.array(["moraine-dammed" if "moraine" in k else "ice-dammed" if "ice" in k else "other" for k in kind])
    rep = dict(events=int(y.sum()), windows=len(y), auroc=round(auroc(y, oof), 3), ci95=boot_auc(y, oof, e),
               by_dam={g: dict(events=int(y[group == g].sum()), auroc=round(auroc(y[group == g], oof[group == g]), 3)) for g in np.unique(group)},
               calibration=platt(y, oof), quantiles=np.quantile(oof, np.linspace(0, 1, 101)).round(5).tolist(),
               median_shift={f: round(float(np.median(X[y == 1, i]) - np.median(X[y == 0, i])), 3) for i, f in enumerate(F)},
               note="Score is a percentile of trigger weather against the same place and season in other years.")
    full = xgb.train(par, xgb.DMatrix(X, y, feature_names=F), 140)
    full.save_model(ROOT / "Backend/models/weather.json")
    rep["top_features"] = [k for k, _ in sorted(full.get_score(importance_type="gain").items(), key=lambda t: -t[1])[:6]]
    (ROOT / "Backend/models/weather_report.json").write_text(json.dumps(rep, indent=1))
    print({k: v for k, v in rep.items() if k != "quantiles"})


if __name__ == "__main__":
    main()

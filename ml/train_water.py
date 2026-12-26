"""Stage 1 of the SAR model: open water per pixel, separated from terrain shadow."""
import json
import sys
from pathlib import Path

import numpy as np
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from brim.sar import PIXEL_FEATURES, db, pixel_features  # noqa: E402


def load(f, rng, n=9000):
    d = np.load(f)
    s, y = d["s1"], d["label"].astype(bool)
    X, Y = [], []
    for i in range(len(s)):
        if np.isfinite(s[i, 0]).mean() < .6:
            continue
        x = pixel_features(db(s[i, 0]), db(s[i, 1]), d["dem"]).reshape(-1, len(PIXEL_FEATURES))
        flat = y.ravel()
        if n:
            pos, neg = np.flatnonzero(flat), np.flatnonzero(~flat)
            k = np.r_[rng.permutation(pos)[:n // 3], rng.permutation(neg)[:n]]
            x, flat = x[k], flat[k]
        X.append(x)
        Y.append(flat)
    return np.concatenate(X), np.concatenate(Y), str(d["split"])


def main():
    rng = np.random.default_rng(0)
    data = {"train": [], "val": [], "test": []}
    for f in sorted((ROOT / "data/cache/chips20").glob("*.npz")):
        split = str(np.load(f)["split"])
        x, y, _ = load(f, rng, 0 if split == "test" else 9000)
        data[split].append((x, y))
    cat = lambda s: (np.concatenate([a for a, _ in data[s]]), np.concatenate([b for _, b in data[s]]))
    (Xt, Yt), (Xv, Yv) = cat("train"), cat("val")
    dt = xgb.QuantileDMatrix(Xt, Yt, feature_names=PIXEL_FEATURES)
    m = xgb.train(dict(objective="binary:logistic", eval_metric="logloss", device="cuda", max_depth=8, eta=.08, subsample=.7, colsample_bytree=.6,
                       min_child_weight=20, reg_lambda=3), dt, 900, evals=[(xgb.DMatrix(Xv, Yv, feature_names=PIXEL_FEATURES), "val")],
                  early_stopping_rounds=40, verbose_eval=False)
    m = m[: m.best_iteration + 1]
    m.set_param({"device": "cpu"})
    tp = fp = fn = base_i = base_u = 0
    for x, y in data["test"]:
        p = m.inplace_predict(x) > .5
        tp, fp, fn = tp + (p & y).sum(), fp + (p & ~y).sum(), fn + (~p & y).sum()
        b = x[:, PIXEL_FEATURES.index("vv_g1")] < -16
        base_i, base_u = base_i + (b & y).sum(), base_u + (b | y).sum()
    rep = dict(chips={k: len(v) for k, v in data.items()}, test_iou=round(float(tp / (tp + fp + fn)), 3), test_precision=round(float(tp / (tp + fp)), 3),
               test_recall=round(float(tp / (tp + fn)), 3), dark_threshold_iou=round(float(base_i / base_u), 3), trees=m.num_boosted_rounds())
    m.save_model(ROOT / "Backend/models/sar_water.json")
    (ROOT / "Backend/models/sar_water_report.json").write_text(json.dumps(rep, indent=1))
    print(rep)


if __name__ == "__main__":
    main()

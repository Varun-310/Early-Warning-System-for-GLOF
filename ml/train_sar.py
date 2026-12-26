"""Stage 2: outburst within 14 days of the last radar pass? Cross-validated by place."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from brim.sar import SEQ_FEATURES, sequence_features  # noqa: E402
from metrics import auprc, auroc, boot_auc, brier, platt  # noqa: E402

CACHE = ROOT / "data/cache/seq_features"
PAR = dict(objective="binary:logistic", max_depth=3, eta=.03, subsample=.7, colsample_bytree=.5, min_child_weight=6, reg_lambda=8)
ROUNDS = 200
_model = None


def one(path):
    global _model
    out = CACHE / (Path(path).stem + ".npy")
    if out.exists():
        return np.load(out)
    if _model is None:
        _model = xgb.Booster()
        _model.load_model(ROOT / "Backend/models/sar_water.json")
        _model.set_param({"device": "cpu", "nthread": 1})
    d = np.load(path)
    f, _ = sequence_features(d["s1"], d["dem"], _model)
    np.save(out, f)
    return f


def table():
    CACHE.mkdir(parents=True, exist_ok=True)
    files = sorted((ROOT / "data/cache/events20").glob("*.npz"))
    with ProcessPoolExecutor(6) as pool:
        X = np.stack(list(pool.map(one, map(str, files), chunksize=4)))
    meta = []
    for f in files:
        d = np.load(f)
        meta.append((int(d["place"]), int(d["label"]), float(d["lat"]), float(d["lon"]), str(d["day"]), str(d["type"]).lower(), str(d["region"])))
    return X, meta


def folds(place, k=8, seed=4):
    keys = np.unique(place)
    np.random.default_rng(seed).shuffle(keys)
    where = {p: i % k for i, p in enumerate(keys)}
    return np.array([where[p] for p in place])


def oof(X, y, place, par=PAR, rounds=ROUNDS, repeats=3):
    P = np.zeros((repeats, len(y)))
    for r in range(repeats):
        fold = folds(place, seed=4 + r)
        for k in np.unique(fold):
            m = xgb.train({**par, "seed": r}, xgb.DMatrix(X[fold != k], y[fold != k]), rounds)
            P[r, fold == k] = m.predict(xgb.DMatrix(X[fold == k]))
    return P.mean(0)


def main():
    X, meta = table()
    place, y = np.array([m[0] for m in meta]), np.array([m[1] for m in meta])
    p = oof(X, y, place)
    a, b = platt(y, p)
    odds = lambda q: np.exp(a * np.log(q / (1 - q)) + b)
    kind = np.array(["ice-dammed" if "ice" in m[5] else "moraine-dammed" if "moraine" in m[5] else "other" for m in meta])
    by = {k: dict(events=int(y[kind == k].sum()), auroc=round(auroc(y[kind == k], p[kind == k]), 3)) for k in np.unique(kind) if 0 < y[kind == k].sum() < (kind == k).sum()}
    dark = [SEQ_FEATURES.index(c) for c in ("area_log", "area_trend")]
    rng = np.random.default_rng(0)
    shuffled = oof(X, rng.permutation(y), place, repeats=1)
    rep = dict(sequences=len(y), outbursts=int(y.sum()), places=int(len(np.unique(place))), auroc=round(auroc(y, p), 3), ci95=boot_auc(y, p, place),
               auprc=round(auprc(y, p), 3), base_rate=round(float(y.mean()), 3), brier=round(brier(y, 1 / (1 + 1 / odds(p))), 3), by_dam=by,
               area_only_auroc=round(auroc(y, oof(X[:, dark], y, place, repeats=1)), 3), shuffled_label_auroc=round(auroc(y, shuffled), 3),
               calibration=[a, b], base_odds=float(y.mean() / (1 - y.mean())), horizon_days=14,
               quantiles=np.quantile(p, np.linspace(0, 1, 101)).round(5).tolist())
    m = xgb.train(PAR, xgb.DMatrix(X, y, feature_names=SEQ_FEATURES), ROUNDS)
    rep["top_features"] = [k for k, _ in sorted(m.get_score(importance_type="gain").items(), key=lambda t: -t[1])[:8]]
    m.save_model(ROOT / "Backend/models/sar_outburst.json")
    (ROOT / "Backend/models/sar_report.json").write_text(json.dumps(rep, indent=1))
    print({k: v for k, v in rep.items() if k != "quantiles"})


if __name__ == "__main__":
    main()

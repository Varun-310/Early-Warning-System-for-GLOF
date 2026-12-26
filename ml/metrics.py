"""Small numpy metrics, so nothing here depends on scikit-learn."""
import numpy as np


def auroc(y, p):
    y, p = np.asarray(y).astype(bool), np.asarray(p, float)
    u, inv, cnt = np.unique(p, return_inverse=True, return_counts=True)
    rank = (np.cumsum(cnt) - (cnt - 1) / 2)[inv]
    n1, n0 = y.sum(), (~y).sum()
    return float((rank[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def auprc(y, p):
    y = np.asarray(y).astype(bool)[np.argsort(-np.asarray(p), kind="stable")]
    tp = np.cumsum(y)
    return float((tp / np.arange(1, len(y) + 1))[y].mean())


def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def reliability(y, p, bins=8):
    y, p = np.asarray(y, float), np.asarray(p, float)
    b = np.minimum((p * bins).astype(int), bins - 1)
    return [dict(predicted=round(float(p[b == i].mean()), 4), observed=round(float(y[b == i].mean()), 4), n=int((b == i).sum()))
            for i in range(bins) if (b == i).any()]


def platt(y, p, iters=200):
    """Logistic recalibration of scores: returns (a, b) for sigmoid(a*logit(p)+b)."""
    y, x = np.asarray(y, float), np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    a, b = 1.0, 0.0
    for _ in range(iters):
        q = 1 / (1 + np.exp(-(a * x + b)))
        w = q * (1 - q) + 1e-9
        g = np.array([((q - y) * x).sum() + 1e-3 * (a - 1), (q - y).sum()])
        h = np.array([[(w * x * x).sum() + 1e-3, (w * x).sum()], [(w * x).sum(), w.sum() + 1e-6]])
        d = np.linalg.solve(h, g)
        a, b = a - d[0], b - d[1]
        if abs(d).max() < 1e-8:
            break
    return float(a), float(b)


def boot_auc(y, p, group=None, n=400, seed=0):
    """95% interval, resampling whole groups when given."""
    rng = np.random.default_rng(seed)
    y, p = np.asarray(y), np.asarray(p)
    g = np.arange(len(y)) if group is None else np.asarray(group)
    idx = {k: np.flatnonzero(g == k) for k in np.unique(g)}
    keys, out = list(idx), []
    for _ in range(n):
        i = np.concatenate([idx[keys[k]] for k in rng.integers(0, len(keys), len(keys))])
        if 0 < y[i].sum() < len(i):
            out.append(auroc(y[i], p[i]))
    return [round(float(v), 3) for v in np.percentile(out, [2.5, 97.5])]

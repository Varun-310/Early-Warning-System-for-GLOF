"""SAR outburst model: reads a sequence of Sentinel-1 passes over one lake.

Stage 1 measures open water per pixel (needed because terrain shadow is as dark as water).
Stage 2 turns the sequence into change signals: filling or draining, surface melt,
surface roughness, and movement of the dam and ice around the lake, and scores the
chance of an outburst in the days after the last pass.
"""
import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter, label

RES = 20.0
PIXEL_FEATURES = ["vv", "vh", "ratio"] + [f"{p}_g{s}" for p in ("vv", "vh") for s in (1, 2, 4, 8)] + \
                 ["vv_std", "vh_std", "slope", "slope_g3", "tpi", "tpi_wide"]
SEQ_FEATURES = ["area_log", "area_trend", "area_last_step", "area_vs_max", "fragments", "lake_vv", "lake_vh", "lake_vv_change", "lake_vv_step",
                "lake_rough", "ring_vv", "ring_change", "ring_abs_change", "ring_match", "scene_vv", "scene_vv_change", "scene_vh_change",
                "melt_share", "melt_share_change", "dark_new", "dark_lost"]


def db(power):
    return 10 * np.log10(np.clip(power, 1e-5, None))


def _fill(a):
    return np.where(np.isfinite(a), a, np.nanmedian(a) if np.isfinite(a).any() else -15.0)


def pixel_features(vv_db, vh_db, dem):
    vv, vh, dem = _fill(vv_db), _fill(vh_db), _fill(dem)
    gy, gx = np.gradient(dem, RES)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    cols = [vv, vh, vv - vh]
    for a in (vv, vh):
        cols += [gaussian_filter(a, s) for s in (1, 2, 4, 8)]
    for a in (vv, vh):
        cols.append(np.sqrt(np.clip(gaussian_filter(a * a, 2) - gaussian_filter(a, 2) ** 2, 0, None)))
    cols += [slope, gaussian_filter(slope, 3), dem - gaussian_filter(dem, 5), dem - gaussian_filter(dem, 20)]
    return np.stack(cols, -1).astype("float32")


def water_probability(model, vv_db, vh_db, dem):
    f = pixel_features(vv_db, vh_db, dem)
    p = model.inplace_predict(f.reshape(-1, f.shape[-1])).reshape(f.shape[:2])
    return np.where(np.isfinite(vv_db), gaussian_filter(p, .7), 0)


def find_lake(prob, reach=85):
    """Main water body near the image centre."""
    lab, n = label(prob > .5)
    if not n:
        return np.zeros(prob.shape, bool)
    yy, xx = np.indices(prob.shape)
    c = prob.shape[0] / 2
    dist = np.hypot(yy - c, xx - c)
    size = np.bincount(lab.ravel(), minlength=n + 1).astype(float)
    near = np.full(n + 1, np.inf)
    np.minimum.at(near, lab.ravel(), dist.ravel())
    score = np.sqrt(size) * np.exp(-near / 25) * (near < reach)
    score[0] = 0
    return lab == score.argmax() if score.max() > 0 else np.zeros(prob.shape, bool)


def sequence_features(stack, dem, model):
    """stack: (passes, 2, h, w) linear power, oldest first; missing passes are all NaN."""
    ok = [i for i in range(len(stack)) if np.isfinite(stack[i, 0]).mean() > .5]
    d = [db(stack[i]) for i in ok]
    prob = [water_probability(model, x[0], x[1], dem) for x in d]
    mean_p = np.mean(prob, 0)
    union = find_lake(np.maximum(mean_p, np.max(prob, 0) * .85))
    if union.sum() < 12:
        yy, xx = np.indices(union.shape)
        c = union.shape[0] / 2
        union = np.hypot(yy - c, xx - c) < 12
    zone = binary_dilation(union, iterations=3)
    ring = binary_dilation(union, iterations=16) & ~zone
    area = np.array([(p[zone] > .5).sum() * RES * RES / 1e6 for p in prob])
    m = lambda x, k: float(np.nanmean(x[k])) if np.isfinite(x[k]).any() else np.nan
    first, last, prev = d[0], d[-1], d[-2]
    s0, s1 = gaussian_filter(_fill(first[0]), 1.5), gaussian_filter(_fill(last[0]), 1.5)
    sp = gaussian_filter(_fill(prev[0]), 1.5)
    r1, r0 = s1[ring] - s1[ring].mean(), sp[ring] - sp[ring].mean()
    melt = lambda x: float(np.nanmean((x[1] < -20) & (x[0] > -30)))
    f = [np.log10(area[-1] + .004), np.log((area[-1] + .02) / (area[0] + .02)), np.log((area[-1] + .02) / (area[-2] + .02)),
         area[-1] / (area.max() + 1e-6), label(prob[-1] * zone > .5)[1], m(last[0], union), m(last[1], union),
         m(last[0], union) - m(first[0], union), m(last[0], union) - m(prev[0], union), float(np.nanstd(s1[union])),
         m(last[0], ring), m(last[0], ring) - m(first[0], ring), float(np.abs(s1 - s0)[ring].mean()),
         float((r1 * r0).mean() / (r1.std() * r0.std() + 1e-6)), float(np.nanmean(last[0])), float(np.nanmean(last[0]) - np.nanmean(first[0])),
         float(np.nanmean(last[1]) - np.nanmean(first[1])), melt(last), melt(last) - melt(first),
         float(((prob[-1] > .5) & (prob[0] < .3))[zone].mean()), float(((prob[-1] < .3) & (prob[0] > .5))[zone].mean())]
    return np.array(f, "float32"), dict(area_km2=area, lake=union, prob=prob)

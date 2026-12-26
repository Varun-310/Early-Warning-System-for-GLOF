"""Rolling features for the sensor model. Same code for training and live use."""
import warnings

import numpy as np

from .simulator import NAMES

WINDOWS = {"1h": 6, "6h": 36, "24h": 144}
HISTORY = 144
FEATURES = [f"{c}__{s}" for c in NAMES for s in
            ["now"] + [f"{k}_{w}" for w in WINDOWS for k in ("mean", "slope", "max")] + ["jump", "gap"]] + \
           ["balance_6h", "rain_24h_sum", "seep_index", "margin_m", "hours_to_crest"]


def window_features(x, crest):
    """x: (runs, HISTORY, channels), oldest first, NaN where a packet was lost.
    crest: surveyed height of the dam crest above the outlet sill (m), per run."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        out = []
        for j in range(x.shape[2]):
            c = x[:, :, j]
            now = np.nanmedian(c[:, -3:], 1)
            cols = [now]
            means = {}
            for name, w in WINDOWS.items():
                s = c[:, -w:]
                h = w // 2
                means[name] = np.nanmean(s, 1)
                cols += [means[name], np.nanmean(s[:, h:], 1) - np.nanmean(s[:, :h], 1), np.nanmax(s, 1)]
            cols += [now - means["24h"], np.isnan(c[:, -36:]).mean(1)]
            out += cols
        i = NAMES.index
        level, flow = x[:, :, i("c_level_m")], x[:, :, i("b_flow_m3s")]
        rain = x[:, :, i("c_rain_mm")]
        fall = np.nanmean(level[:, -18:], 1) - np.nanmean(level[:, -36:-18], 1)
        out.append(fall * 1000 / (1 + np.nanmean(flow[:, -36:], 1)))       # level change not explained by flow
        out.append(np.nansum(rain, 1))
        turb, pore = x[:, :, i("b_turbidity_ntu")], x[:, :, i("c_pore_kpa")]
        out.append((np.nanmean(turb[:, -18:], 1) - np.nanmean(turb[:, :72], 1)) * np.clip(np.nanmean(pore[:, -18:], 1) - np.nanmean(pore[:, :72], 1), 0, None))
        margin = crest - np.nanmedian(level[:, -3:], 1)
        rise = (np.nanmean(level[:, -6:], 1) - np.nanmean(level[:, -24:-18], 1)) / 3        # m per hour
        out.append(margin)
        out.append(np.clip(margin / np.clip(rise, .01, None), 0, 200))
    return np.stack(out, 1).astype("float32")

"""Strict count: outbursts whose warning STARTED after the trouble began, not one already on from an earlier false alarm."""
import json

import numpy as np
import xgboost as xgb

from train_sensor import HISTORY, HOURS, ROOT, StageMachine, combine, replay

path = ROOT / "Backend/models/sensor_report.json"
rep, models, cals = json.loads(path.read_text()), {}, {}
for h in HOURS:
    models[h] = xgb.Booster()
    models[h].load_model(ROOT / f"Backend/models/sensor_{h}.json")
    models[h].set_param({"device": "cpu"})
    a, b = rep[h]["calibration"]
    cals[h] = lambda p, a=a, b=b: 1 / (1 + np.exp(-(a * np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))) + b)))
total = caught = fresh = carried = rule = rule_fresh = 0
for burst, sc, onset, ks, P6, P24, gone, fixed in replay(models, cals, "test", 5, 120, 900):
    for i in range(len(burst)):
        b = burst[i]
        if not (np.isfinite(b) and b > HISTORY):
            continue
        m, on = StageMachine(rep["6h"]["alarm_threshold"]), []
        for j in range(len(ks)):
            m.step(P6[j, i], combine(P24[j, i], 0.0), bool(gone[j, i]))
            on.append(m.stage in ("warning", "outburst"))
        on = np.array(on)
        t = (ks < b) & (ks >= onset[i] - 6)
        starts = on & ~np.r_[False, on[:-1]]
        ok = bool((on & t).any())
        total += 1
        caught += ok
        fresh += bool((starts & t).any())
        carried += ok and not bool((starts & t).any())
        f = fixed[HISTORY:, i]
        fs = f & ~np.r_[False, f[:-1]]
        rule += bool((f & t).any())
        rule_fresh += bool((fs & t).any())
rep["strict"] = dict(outbursts=total, caught=caught, warning_started_after_trigger=fresh, already_on=carried, rule_caught=rule, rule_started_after_trigger=rule_fresh)
path.write_text(json.dumps(rep, indent=1))
print(rep["strict"])

"""Sensor outburst model: probability of an outburst within 6 h and within 24 h.

Trained on the digital twin (simulated sensors, real ERA5 weather). Runs are split by
weather year, so test runs see weather, lakes and faults the model never saw.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from brim.features import FEATURES, HISTORY, window_features  # noqa: E402
from brim.simulator import NAMES, SCENARIOS, Params, Twin  # noqa: E402
from brim.stages import SIGN_STEPS, StageMachine, breach_signs, combine  # noqa: E402
from metrics import auprc, auroc, brier, platt, reliability  # noqa: E402

DAYS, STEPS = 12, 12 * 144
HOURS = {"6h": 36, "24h": 144}
MIX = [.15, .13, .13, .14, .11, .09, .06, .08, .11]
W = pd.read_csv(ROOT / "data/raw/weather_south_lhonak_hourly.csv", parse_dates=["time"])
YEARS = {"train": range(2012, 2021), "val": range(2021, 2023), "test": range(2023, 2026)}


def simulate(split, batches, runs, seed):
    rng = np.random.default_rng(seed)
    for _ in range(batches):
        year = int(rng.choice(list(YEARS[split])))
        t0 = pd.Timestamp(f"{year}-05-15") + pd.Timedelta(days=int(rng.integers(0, 140)))
        w = W[(W.time >= t0) & (W.time < t0 + pd.Timedelta(days=DAYS))].reset_index(drop=True)
        sc = rng.choice(len(MIX), runs, p=MIX)
        twin = Twin(Params.sample(runs, rng), sc, rng.integers(HISTORY + 20, STEPS - 200, runs), rng)
        warm = rng.normal(0, 1.5)
        obs = np.empty((STEPS, runs, len(NAMES)), "float32")
        for k in range(STEPS):
            r = w.iloc[min(k // 6, len(w) - 1)]
            obs[k] = twin.step(r.temperature_2m + warm, r.precipitation, r.relative_humidity_2m, (k / 6) % 24)
        yield obs, twin.outburst_at, sc, twin.onset, twin.p.freeboard


def table(split, batches, runs, seed, per_run=26, uniform=False):
    """Training rows are denser after a problem starts. Calibration and test rows are uniform in time, as in live use."""
    rng = np.random.default_rng(seed + 1)
    X, Y, S = [], [], []
    for obs, burst, sc, onset, crest in simulate(split, batches, runs, seed):
        for i in range(runs):
            end = int(min(burst[i], STEPS - 145))
            if end <= HISTORY:
                continue
            ks = rng.integers(HISTORY, end + 1, per_run // 2)
            lo = HISTORY if uniform else max(HISTORY, int(min(onset[i], end - 1)))
            ks = np.unique(np.concatenate([ks, rng.integers(lo, end + 1, per_run - len(ks))]))
            ks = ks[ks <= end]
            win = np.stack([obs[k - HISTORY:k, i] for k in ks])
            X.append(window_features(win, np.full(len(ks), crest[i])))
            Y.append(np.stack([(burst[i] - ks >= 0) & (burst[i] - ks <= h) for h in HOURS.values()], 1))
            S.append(np.full(len(ks), sc[i]))
    return np.concatenate(X), np.concatenate(Y).astype(int), np.concatenate(S)


def replay(models, cals, split, batches, runs, seed):
    """Forecasts for whole runs, every 10 minutes."""
    out = []
    for obs, burst, sc, onset, crest in simulate(split, batches, runs, seed):
        ks = np.arange(HISTORY, STEPS)
        P6, P24, gone = (np.empty((len(ks), runs)) for _ in range(3))
        for j, k in enumerate(ks):
            X = window_features(obs[k + 1 - HISTORY:k + 1].transpose(1, 0, 2), crest)
            P6[j], P24[j] = (cals[h](models[h].inplace_predict(X)) for h in ("6h", "24h"))
            gone[j] = breach_signs(obs[k + 1 - SIGN_STEPS:k + 1].transpose(1, 0, 2))
        level, tilt = obs[:, :, NAMES.index("c_level_m")], obs[:, :, NAMES.index("a_tilt_deg")]
        out.append((burst, sc, onset, ks, P6, P24, gone, (level > .6 * crest[None]) | (tilt > 1.0)))
    return out


def pick_limit(runs):
    """On validation years: the limit with the fewest false alarms that still warns before 98% of outbursts."""
    best = None
    for limit in (.35, .45, .55, .65, .75, .85, .93):
        a = alarm_study(runs, limit)
        print("limit", limit, "caught", a["caught"], "of", a["outbursts"], "false", a["quiet_runs_with_false_alarm"], "of", a["quiet_runs"], flush=True)
        if a["caught"] >= .98 * a["outbursts"] and (best is None or a["quiet_runs_with_false_alarm"] <= best[1]):
            best = (limit, a["quiet_runs_with_false_alarm"])
    return best[0] if best else .35


def alarm_study(replayed, limit, lift=0.0, **cap):
    """Score whole unseen runs through the same alert stages the app uses."""
    res = {s: dict(runs=0, outbursts=0, caught=0, declared=0, leads=[], false_runs=0) for s in SCENARIOS}
    rule_hits, rule_false, total_b, quiet, false_burst = 0, 0, 0, 0, 0
    for burst, sc, onset, ks, P6, P24, gone, rule in replayed:
        for i in range(len(burst)):
            machine, stages = StageMachine(limit), []
            for j in range(len(ks)):
                machine.step(P6[j, i], combine(P24[j, i], lift, **cap), bool(gone[j, i]))
                stages.append(machine.stage)
            stages = np.array(stages)
            alarm = ks[(stages == "warning") | (stages == "outburst")]
            burst_call = ks[stages == "outburst"]
            r, b = res[SCENARIOS[sc[i]]], burst[i]
            r["runs"] += 1
            rfirst = np.flatnonzero(rule[HISTORY:, i]) + HISTORY
            if np.isfinite(b) and b > HISTORY:
                r["outbursts"] += 1
                total_b += 1
                ok = alarm[(alarm < b) & (alarm >= onset[i] - 6)]
                rule_hits += bool(((rfirst < b) & (rfirst >= onset[i] - 6)).any())
                false_burst += bool((burst_call < b - 1).any())
                r["declared"] += bool(((burst_call >= b - 1) & (burst_call <= b + 12)).any())
                if len(ok):
                    r["caught"] += 1
                    r["leads"].append((b - ok[0]) / 6)
            elif not np.isfinite(b):
                quiet += 1
                r["false_runs"] += bool(len(alarm))
                false_burst += bool(len(burst_call))
                rule_false += bool(len(rfirst))
    out = {}
    for s, r in res.items():
        l = r.pop("leads")
        out[s] = {**r, "median_lead_h": round(float(np.median(l)), 1) if l else None, "p10_lead_h": round(float(np.percentile(l, 10)), 1) if l else None}
    caught = sum(r["caught"] for r in out.values())
    false = sum(r["false_runs"] for r in out.values())
    return dict(by_scenario=out, outbursts=total_b, caught=caught, quiet_runs=quiet, quiet_runs_with_false_alarm=false,
                declared=sum(r["declared"] for r in out.values()), false_outburst_calls=false_burst, run_days=DAYS - 1, fixed_threshold_rule=dict(caught=rule_hits, false_alarm_runs=rule_false))


def main():
    Xt, Yt, _ = table("train", 20, 150, 1)
    Xv, Yv, _ = table("val", 7, 150, 2, uniform=True)
    Xs, Ys, _ = table("test", 8, 150, 3, uniform=True)
    print("rows", len(Xt), len(Xv), len(Xs), "positive share", Yt.mean(0).round(3), flush=True)
    out, models, cals, report = ROOT / "Backend/models", {}, {}, {}
    for j, h in enumerate(HOURS):
        dt, dv = (xgb.QuantileDMatrix(Xt, Yt[:, j], feature_names=FEATURES), xgb.DMatrix(Xv, Yv[:, j], feature_names=FEATURES))
        m = xgb.train(dict(objective="binary:logistic", eval_metric="logloss", device="cuda", max_depth=6, eta=.05, subsample=.8,
                           colsample_bytree=.5, min_child_weight=8, reg_lambda=3), dt, 1200, evals=[(dv, "val")], early_stopping_rounds=50, verbose_eval=False)
        m = m[: m.best_iteration + 1]
        m.set_param({"device": "cpu"})
        a, b = platt(Yv[:, j], m.inplace_predict(Xv))
        cal = lambda p, a=a, b=b: 1 / (1 + np.exp(-(a * np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))) + b)))
        p = cal(m.inplace_predict(Xs))
        gain = sorted(m.get_score(importance_type="gain").items(), key=lambda t: -t[1])[:8]
        report[h] = dict(auroc=round(auroc(Ys[:, j], p), 4), auprc=round(auprc(Ys[:, j], p), 4), base_rate=round(float(Ys[:, j].mean()), 4),
                         brier=round(brier(Ys[:, j], p), 4), reliability=reliability(Ys[:, j], p), calibration=[a, b],
                         trees=m.num_boosted_rounds(), top_features=[g[0] for g in gain])
        m.save_model(out / f"sensor_{h}.json")
        models[h] = m
        cals[h] = cal
        print(h, {k: v for k, v in report[h].items() if k != "reliability"}, flush=True)
    limit = pick_limit(replay(models, cals, "val", 3, 120, 700))
    report["6h"]["alarm_threshold"] = limit
    report["alarms"] = alarm_study(replay(models, cals, "test", 5, 120, 900), limit)
    report["data"] = dict(kind="simulated sensors, real ERA5 weather", train_years="2012-2020", val_years="2021-2022", test_years="2023-2025",
                          rows=[len(Xt), len(Xv), len(Xs)], features=len(FEATURES))
    (out / "sensor_report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report["alarms"], indent=1))


def study_lift():
    """Same test runs, if the radar, weather and terrain lift (0 to 1) were allowed to cause warnings, and as shipped."""
    path = ROOT / "Backend/models/sensor_report.json"
    rep, models, cals = json.loads(path.read_text()), {}, {}
    for h in HOURS:
        models[h] = xgb.Booster()
        models[h].load_model(ROOT / f"Backend/models/sensor_{h}.json")
        models[h].set_param({"device": "cpu"})
        a, b = rep[h]["calibration"]
        cals[h] = lambda p, a=a, b=b: 1 / (1 + np.exp(-(a * np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))) + b)))
    runs = replay(models, cals, "test", 5, 120, 900)
    keep = ("caught", "outbursts", "quiet_runs_with_false_alarm", "quiet_runs", "declared", "false_outburst_calls")
    rep["with_lift"] = {str(l): {**{k: a[k] for k in keep}, "median_lead_h": {s: a["by_scenario"][s]["median_lead_h"] for s in SCENARIOS[:3]}}
                        for l in (.7, 1.0) for a in [alarm_study(runs, rep["6h"]["alarm_threshold"], l, cap=1)]}
    shipped = alarm_study(runs, rep["6h"]["alarm_threshold"], 1.0)
    assert all(shipped[k] == rep["alarms"][k] for k in keep), "the shipped rule must score like the sensors alone"
    path.write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep["with_lift"], indent=1))


if __name__ == "__main__":
    study_lift() if "--lift" in sys.argv else main()

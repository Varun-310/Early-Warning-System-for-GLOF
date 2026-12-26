"""Live stations: one digital twin per lake, scored every simulated ten minutes."""
import json
import math
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import xgboost as xgb

from .features import FEATURES, HISTORY, window_features
from .stages import SIGN_STEPS, StageMachine, breach_signs, combine
from .simulator import CHANNELS, NAMES, SCENARIOS, STEP_MIN, Params, Twin

BASE = Path(__file__).resolve().parents[1]
MODELS, DATA = BASE / "models", BASE / "data"
HARDWARE_FRESH_S = 1800         # stations report every 10 minutes; three missed reports count as silence
DRILLS = {"piping": "Leak through the dam", "impulse_wave": "Ice avalanche into the lake", "overtopping": "Blocked outlet and heavy rain",
          "seepage_heals": "Leak that seals itself", "quake": "Earthquake, dam holds", "sensor_fault": "Broken sensor", "normal": "Quiet conditions"}


def logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


class SensorModel:
    def __init__(self):
        self.report = json.loads((MODELS / "sensor_report.json").read_text())
        self.boosters = {}
        for h in ("6h", "24h"):
            b = xgb.Booster()
            b.load_model(MODELS / f"sensor_{h}.json")
            b.set_param({"device": "cpu", "nthread": 2})
            self.boosters[h] = b
        self.threshold = self.report["6h"]["alarm_threshold"]

    def predict(self, windows, crest):
        X = window_features(windows, crest)
        out = {}
        for h, b in self.boosters.items():
            a, c = self.report[h]["calibration"]
            out[h] = [sigmoid(a * logit(p) + c) for p in b.inplace_predict(X)]
        return out, X

    def explain(self, x):
        """Exact tree SHAP for the 24 h model, summed per sensor channel (log-odds)."""
        c = self.boosters["24h"].predict(xgb.DMatrix(x[None], feature_names=FEATURES), pred_contribs=True)[0][:-1]
        extra = {"balance_6h": "c_level_m", "rain_24h_sum": "c_rain_mm", "seep_index": "b_turbidity_ntu", "margin_m": "c_level_m", "hours_to_crest": "c_level_m"}
        total = dict.fromkeys(NAMES, 0.0)
        for f, v in zip(FEATURES, c):
            total[extra.get(f) or f.split("__")[0]] += float(v)
        return [dict(channel=k, label=CHANNELS[k], push=round(v, 3)) for k, v in sorted(total.items(), key=lambda t: -abs(t[1]))]


class Station:
    """One monitored lake."""

    def __init__(self, lake, weather, model, seed):
        self.lake, self.weather, self.model = lake, weather, model
        self.lock = threading.Lock()
        self.seed = seed
        self.log = deque(maxlen=200)
        self.hardware = {}
        self.tilt_zero = {}
        self.reset()

    def reset(self):
        rng = np.random.default_rng(self.seed)
        area = self.lake["area_2023_m2"]
        one = lambda v: np.array([float(v)])
        if self.lake["id"] == "south-lhonak":
            p = Params.south_lhonak()
        else:
            p = Params(one(area), one(3 + 3 * rng.random()), one(18 + 14 * rng.random()), one(area * 7), one(area * 20), one(6 + 4 * rng.random()), one(1.0))
        self.twin = Twin(p, [SCENARIOS.index("normal")], [0], rng)
        for k in self.twin.show:
            self.twin.show[k][:] = 1.0
        self.crest = float(p.freeboard[0])
        self.obs = deque(maxlen=HISTORY * 3)
        self.risk = deque(maxlen=HISTORY * 3)
        self.k = 0
        self.machine, self.blind, self.scenario = StageMachine(self.model.threshold), False, "normal"
        self.burst_seen = None
        self.why = []
        for _ in range(HISTORY + 60):
            self._sense()

    @property
    def clock(self):
        return self.weather["start"] + timedelta(minutes=STEP_MIN * self.k)

    def _sense(self):
        w = self.weather
        i = (self.k // 6) % len(w["t"])
        lapse = -6.5 * (self.lake["elevation"] - 5194) / 1000
        o = self.twin.step(w["t"][i] + lapse, w["p"][i], w["h"][i], (self.k / 6) % 24)[0]
        now = time.time()
        for ch, (v, at) in self.hardware.items():
            # Once a real sensor has reported, silence shows as missing data, never as a simulated value.
            o[NAMES.index(ch)] = v if now - at < HARDWARE_FRESH_S else np.nan
        self.obs.append(o)
        self.k += 1

    def window(self):
        return np.array(list(self.obs)[-HISTORY:], "float32")

    def ingest(self, readings, station):
        if "accel" in readings:
            x, y, z = readings.pop("accel")
            tilt = math.degrees(math.atan2(math.hypot(x, y), abs(z) or 1e-6))
            zero = self.tilt_zero.setdefault(station, tilt)
            if station == 1:
                readings["a_tilt_deg"] = abs(tilt - zero)
        now = time.time()
        for ch, v in readings.items():
            if ch in NAMES and math.isfinite(v):
                self.hardware[ch] = (float(v), now)
        return {k: v for k, (v, _) in self.hardware.items()}

    def field(self):
        """Channels wired to real hardware, and whether each is still reporting."""
        now = time.time()
        return {k: now - at < HARDWARE_FRESH_S for k, (_, at) in self.hardware.items()}

    def judge(self, p6, p24, lift):
        o = np.array(list(self.obs)[-SIGN_STEPS:])
        combined = combine(p24, lift)
        self.risk.append((round(combined, 4), round(p6, 4), round(p24, 4)))
        # Two hours with hardly any packets is not a calm lake, it is a blind one.
        self.blind = float(np.isfinite(o[-12:]).mean()) < .34
        if self.blind and self.machine.stage != "outburst":
            return
        was = self.machine.step(p6, combined, bool(breach_signs(o[None])[0]))
        if was:
            if self.machine.stage == "outburst":
                self.burst_seen = self.k
            self.log.appendleft(dict(at=self.clock.isoformat(), lake=self.lake["id"], name=self.lake["name"], stage=self.machine.stage, was=was, risk=round(combined, 3)))

    @property
    def stage(self):
        return "nodata" if self.blind and self.machine.stage != "outburst" else self.machine.stage


class Fleet:
    """All stations, advanced together on one thread."""

    def __init__(self, lakes, lift_for):
        raw = json.loads((DATA / "twin_weather.json").read_text())
        self.weather = dict(start=datetime.fromisoformat(raw["start"]), t=raw["t"], p=raw["p"], h=raw["h"])
        self.model = SensorModel()
        self.stations = {l["id"]: Station(l, self.weather, self.model, 40 + i) for i, l in enumerate(lakes)}
        self.lift_for = lift_for
        self.speed = 1.0            # simulated 10-minute steps per second
        self.running = True
        for _ in range(60):
            self.tick(explain=False)
        self.tick()

    def tick(self, explain=True):
        st = list(self.stations.values())
        for s in st:
            with s.lock:
                s._sense()
        crest = np.array([s.crest for s in st])
        probs, X = self.model.predict(np.stack([s.window() for s in st]), crest)
        for i, s in enumerate(st):
            with s.lock:
                s.judge(probs["6h"][i], probs["24h"][i], self.lift_for(s.lake["id"]))
                if explain:
                    s.why = self.model.explain(X[i])

    def loop(self):
        while self.running:
            t = time.time()
            if self.speed > 0:
                self.tick()
            time.sleep(max(.02, (1 / self.speed if self.speed > 0 else .25) - (time.time() - t)))

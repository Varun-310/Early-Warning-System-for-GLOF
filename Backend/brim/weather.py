"""Trigger weather: last 30 days plus the forecast, scored against past years at the same place."""
import json
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import xgboost as xgb

BASE = Path(__file__).resolve().parents[1]
F = ["t_1d", "t_3d", "t_7d", "t_30d", "t_trend", "t_max_7d", "thaw_14d", "p_1d", "p_3d", "p_7d", "p_30d", "p_max_7d", "rain_on_warm", "snow_30d"]
LABEL = {"t_1d": "Warm last two days", "t_3d": "Warm last three days", "t_7d": "Warm last week", "t_30d": "Warm month", "t_trend": "Warming trend",
         "t_max_7d": "Hottest day this week", "thaw_14d": "Two weeks of thaw", "p_1d": "Rain last two days", "p_3d": "Rain last three days",
         "p_7d": "Rain this week", "p_30d": "Rain this month", "p_max_7d": "Wettest day this week", "rain_on_warm": "Rain on melting snow", "snow_30d": "Snowfall this month"}
DAILY = "temperature_2m_mean,temperature_2m_max,precipitation_sum,snowfall_sum"


def features(t, tx, p, s):
    t, tx, p, s = (np.array([np.nan if v is None else v for v in a], float) for a in (t, tx, p, s))
    return [np.nanmean(t[-2:]), np.nanmean(t[-3:]), np.nanmean(t[-7:]), np.nanmean(t), np.nanmean(t[-7:]) - np.nanmean(t[-21:-7]),
            np.nanmax(tx[-7:]), np.nansum(np.clip(t[-14:], 0, None)), np.nansum(p[-2:]), np.nansum(p[-3:]), np.nansum(p[-7:]), np.nansum(p),
            np.nanmax(p[-7:]), np.nansum(p[-7:] * (t[-7:] > 1)), np.nansum(s)]


def _get(host, **q):
    url = f"https://{host}?" + urllib.parse.urlencode(q, safe=",")
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)["daily"]


class WeatherModel:
    def __init__(self):
        self.report = json.loads((BASE / "models/weather_report.json").read_text())
        self.q = np.array(self.report["quantiles"])
        self.b = xgb.Booster()
        self.b.load_model(BASE / "models/weather.json")
        self.cache, self.normals = {}, {}

    def normal(self, lake, month, dom):
        """Mean of each feature at this place over six recent years, for windows ending on this same day (ERA5)."""
        dom = min(dom, 28)
        key = (lake["id"], month, dom)
        if key not in self.normals:
            path = BASE / "data/normals.json"
            saved = json.loads(path.read_text()) if path.exists() else {}
            name = f"{lake['id']}:{month:02d}-{dom:02d}"
            if name not in saved:
                rows, y0 = [], date.today().year - 1
                for y in range(y0 - 6, y0):
                    end = date(y, month, dom)
                    d = _get("archive-api.open-meteo.com/v1/archive", latitude=lake["lat"], longitude=lake["lon"], start_date=str(end - timedelta(days=30)),
                             end_date=str(end), daily=DAILY, timezone="UTC", models="era5")
                    rows.append(features(*(d[k] for k in DAILY.split(","))))
                saved[name] = np.mean(rows, 0).round(4).tolist()
                saved = {k: v for k, v in saved.items() if not k.startswith(lake["id"] + ":") or k == name}
                path.write_text(json.dumps(saved))
            self.normals[key] = np.array(saved[name])
        return self.normals[key]

    def score(self, x):
        d = xgb.DMatrix(np.array([x], "float32"), feature_names=F)
        p = float(self.b.predict(d)[0])
        a, c = self.report["calibration"]
        odds = np.exp(a * np.log(p / (1 - p)) + c)
        push = self.b.predict(d, pred_contribs=True)[0][:-1]
        # the training set has one outburst window for every six ordinary ones
        return dict(percentile=round(float(np.interp(p, self.q, np.arange(101))), 1), lift=round(float(np.log(odds * 6)), 3),
                    drivers=[dict(label=LABEL[F[i]], push=round(float(push[i]), 3)) for i in np.argsort(-np.abs(push))[:5]])

    def outlook(self, lake):
        hit = self.cache.get(lake["id"])
        if hit and time.time() - hit[0] < 3600:
            return hit[1]
        d = _get("api.open-meteo.com/v1/forecast", latitude=lake["lat"], longitude=lake["lon"], daily=DAILY, past_days=37, forecast_days=8, timezone="UTC")
        cols = [d[k] for k in DAILY.split(",")]
        days = d["time"]
        today = str(date.today())
        i0 = days.index(today) if today in days else len(days) - 8
        base = self.normal(lake, int(days[i0][5:7]), int(days[i0][8:10]))
        scores = []
        for i in range(31, len(days)):
            s = self.score(np.array(features(*(c[i - 30:i + 1] for c in cols))) - base)
            frozen = max((v for v in cols[1][i - 13:i + 1] if v is not None), default=0) < 0
            if frozen:                                  # no melt for two weeks: weather cannot be feeding the lake
                s["lift"] = min(s["lift"], -.7)
            scores.append(dict(day=days[i], forecast=i > i0, frozen=frozen, **s))
        now = next(s for s in scores if s["day"] == days[i0])
        out = dict(lake=lake["id"], today=days[i0], now=now, scores=scores, source="Open-Meteo",
                   days=[dict(day=a, t=b, tmax=c, p=e, snow=f, forecast=k > i0) for k, (a, b, c, e, f) in enumerate(zip(days, *cols))])
        self.cache[lake["id"]] = (time.time(), out)
        return out

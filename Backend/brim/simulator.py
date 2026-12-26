"""Digital twin of a moraine-dammed glacial lake and its three sensor stations.

The lake is a water balance driven by real hourly ERA5 weather: melt and rain in,
channel outflow out. Outbursts come from a dam-breach model (erosion that feeds on
its own discharge), started by one of three real-world mechanisms. The stations
sample that state with realistic noise, drift, dropouts and battery behaviour.

Everything is vectorised over runs: training uses thousands, the live twin uses one.
"""
from dataclasses import dataclass

import numpy as np

STEP_MIN = 10
DT = STEP_MIN * 60.0
G = 9.81

# What each run can contain. Only the first three can end in an outburst.
SCENARIOS = ["piping", "overtopping", "impulse_wave", "normal", "wet_spell", "wave_no_breach", "quake", "sensor_fault", "seepage_heals"]
CHANNELS = {
    # station A, on the moraine dam (MPU6050, DHT22, vibration)
    "a_tilt_deg": "Dam tilt", "a_vibration": "Dam vibration", "a_air_temp_c": "Air temperature", "a_humidity_pct": "Humidity",
    # station B, at the outlet channel (flow meter, DS18B20, turbidity)
    "b_flow_m3s": "Outlet flow", "b_water_temp_c": "Water temperature", "b_turbidity_ntu": "Turbidity",
    # station C, in the lake (pressure transducer, tipping-bucket rain gauge, seepage pore pressure)
    "c_level_m": "Lake level", "c_rain_mm": "Rain", "c_pore_kpa": "Dam pore pressure",
}
NAMES = list(CHANNELS)
STATION = {"a": "Moraine dam", "b": "Outlet channel", "c": "Lake"}


@dataclass
class Params:
    """Physical properties; ranges cover the monitored Himalayan lakes."""
    area: np.ndarray        # lake area, m2
    freeboard: np.ndarray   # crest height above the normal outlet sill, m
    head: np.ndarray        # drainable depth if the dam fails, m
    glacier: np.ndarray     # contributing glacier area, m2
    catchment: np.ndarray   # rain catchment, m2
    channel: np.ndarray     # outlet channel width, m
    erod: np.ndarray        # breach erodibility

    @classmethod
    def sample(cls, n, rng):
        area = np.exp(rng.uniform(np.log(4e5), np.log(2.4e6), n))
        return cls(area, rng.uniform(1.5, 8, n), rng.uniform(12, 45, n), area * rng.uniform(4, 14, n),
                   area * rng.uniform(12, 30, n), rng.uniform(4, 12, n), np.exp(rng.uniform(np.log(.5), np.log(2.2), n)))

    @classmethod
    def south_lhonak(cls):
        one = lambda v: np.array([float(v)])
        return cls(one(1.60e6), one(4.5), one(26), one(12.5e6), one(33e6), one(9), one(1.0))


class Twin:
    def __init__(self, params: Params, scenario, onset, rng):
        """scenario: index into SCENARIOS per run; onset: step at which its trigger begins."""
        self.p, self.rng = params, rng
        n = self.n = len(params.area)
        self.scenario = np.asarray(scenario).copy()
        self.onset = np.asarray(onset, float).copy()
        self.k = 0
        self.melt_store = np.zeros(n)
        self.rain_store = np.zeros(n)
        self.level = np.full(n, 0.6)            # above outlet sill, m
        self.pipe = np.zeros(n)                 # seepage pipe discharge, m3/s
        self.damage = np.zeros(n)               # 0 intact .. 1 breached
        self.breach_w = np.zeros(n)
        self.breach_d = np.zeros(n)
        self.tilt = np.zeros(n)
        self.outburst_at = np.full(n, np.inf)
        self.water_t = np.full(n, 3.0)
        self.breach_q = np.zeros(n)
        self.stage = np.zeros(n)
        self.rain_boost = rng.uniform(6, 14, n)
        self.pipe_rate = np.exp(rng.uniform(np.log(.018), np.log(.07), n))     # days to hours of warning
        self.wave_h = rng.uniform(.8, 1.7, n)
        self.battery = {s: rng.uniform(70, 100, n) for s in "abc"}
        self.bias = {c: rng.normal(0, s, n) for c, s in dict(a_tilt_deg=.05, a_air_temp_c=.4, a_humidity_pct=2, b_water_temp_c=.2, c_level_m=.02, c_pore_kpa=1.5).items()}
        # how strongly each dam shows its damage: varies between sites, sometimes barely at all
        self.show = {k: np.exp(rng.normal(0, .8, n)) * (rng.random(n) > .18) for k in ("tilt", "vib", "turb", "pore")}
        self.heal_at = rng.uniform(.12, .75, n)         # damage at which a leak seals itself
        self.healed = np.zeros(n, bool)
        self.wind = np.zeros(n)
        self.gain_flow = rng.normal(1, .06, n)
        self.fault_ch = rng.integers(0, len(NAMES), n)
        self.fault_kind = rng.integers(0, 3, n)
        self.stuck = np.full(n, np.nan)
        self.ar = np.zeros((n, len(NAMES)))
        self.flick = rng.uniform(.002, .02, n)

    def is_(self, name):
        return self.scenario == SCENARIOS.index(name)

    def start(self, name):
        """Trigger a scenario now (live drills)."""
        self.scenario[:] = SCENARIOS.index(name)
        self.onset[:] = self.k
        if name in ("impulse_wave", "overtopping"):      # a drill plays the severe version
            self.wave_h[:], self.rain_boost[:] = 1.7, 22
            self.p.erod[:] = np.maximum(self.p.erod, 1.6)

    def step(self, temp_c, rain_mm_h, humidity=70.0, hour=12.0):
        p, rng, n = self.p, self.rng, self.n
        active = self.k >= self.onset
        since = np.maximum(self.k - self.onset, 0)
        broken = np.isfinite(self.outburst_at)

        # forcing
        rain = np.broadcast_to(np.asarray(rain_mm_h, float), (n,)).copy()
        storm = active & (self.is_("overtopping") | self.is_("wet_spell"))
        shape = np.clip(since / 60, 0, 1) * np.where(self.is_("wet_spell"), .42, 1.0) * (since < 6 * 24 * 4)
        rain = np.where(storm, rain + self.rain_boost * shape * (.6 + .8 * rng.random(n)), rain)
        solid = np.clip((1.5 - temp_c) / 3, 0, 1)
        sun = np.clip(np.sin((hour - 6) / 12 * np.pi), 0, 1)
        melt = np.clip(temp_c + 2.5 * sun, 0, None) * 6.0 / 86400 / 1000 * p.glacier
        self.melt_store += DT * melt
        self.rain_store += DT * rain * (1 - solid) / 3.6e6 * p.catchment * .55
        q_melt, q_rain = self.melt_store / (9 * 3600), self.rain_store / (7 * 3600)
        self.melt_store -= DT * q_melt
        self.rain_store -= DT * q_rain

        # impulse wave from an ice or rock avalanche
        hit = active & (since == 0) & (self.is_("impulse_wave") | self.is_("wave_no_breach"))
        run_up = np.where(hit, self.wave_h * p.freeboard * np.where(self.is_("impulse_wave"), 1.0, .4), 0)
        self.damage = np.where(hit & (self.level + run_up > p.freeboard), np.maximum(self.damage, rng.uniform(.2, .6, n)), self.damage)
        ringing = active & (self.is_("impulse_wave") | self.is_("wave_no_breach")) & (since < 18)
        slosh = np.where(ringing, run_up + self.wave_h * .5 * np.exp(-since / 5) * np.cos(since * 1.9), 0)

        # internal erosion
        leak = self.is_("piping") | self.is_("seepage_heals")
        self.healed |= self.is_("seepage_heals") & (self.damage >= self.heal_at)
        piping = active & leak & ~broken & ~self.healed
        self.pipe = np.where(piping, np.minimum((self.pipe + .02) * (1 + self.pipe_rate * (.7 + .6 * rng.random(n))), 40), self.pipe * .97)
        self.damage = np.where(piping, np.maximum(self.damage, np.clip((self.pipe / 14), 0, 1)), self.damage)

        # overtopping erodes the crest
        over = np.clip(self.level - p.freeboard, 0, None)
        self.damage += np.where(over > 0, .02 + .25 * over, 0) * p.erod
        self.damage = np.where((self.damage > .28) & ~broken & self.is_("impulse_wave"), self.damage + .05 * p.erod * rng.random(n), self.damage)
        new = (self.damage >= 1) & ~broken
        self.outburst_at[new] = self.k
        self.breach_w[new] = 6.0
        self.breach_d[new] = np.maximum(p.freeboard - self.level, 0)[new] + 1.5     # the cut opens below the waterline
        broken = np.isfinite(self.outburst_at)

        # breach: discharge widens and deepens the cut until the lake runs out of head
        crest = p.freeboard - self.breach_d
        drop = np.clip(self.level - crest, 0, None)
        bq = np.where(broken, 1.7 * self.breach_w * drop ** 1.5, 0)
        grow = np.where(broken, p.erod * np.clip(np.sqrt(np.maximum(drop, 0)) / 5, 0, 1), 0)
        self.breach_d = np.minimum(self.breach_d + 2.2 * grow, np.where(broken, p.freeboard + p.head, 0))
        self.breach_w = np.where(broken, np.minimum(self.breach_w + 6.5 * grow, 95), 0)
        max_q = .5 * np.clip(self.level + p.head, 0, None) * p.area / DT
        self.breach_q = np.minimum(bq, max_q)

        jam = np.where(active & self.is_("overtopping"), .15, 1.0)          # ice and debris block the outlet
        sill = 1.7 * p.channel * jam * np.clip(self.level, 0, None) ** 1.5
        spill = 1.7 * 40 * over ** 1.5
        self.level = self.level + DT * (q_melt + q_rain + .4 - sill - spill - self.pipe - self.breach_q) / p.area
        self.level = np.maximum(self.level, -p.head)
        self.water_t += (np.clip(1.5 + .25 * temp_c, .1, 7) - self.water_t) * .01

        flow = sill + spill + self.breach_q + .8 * self.pipe
        self.tilt += np.where(broken, 1.2, self.show["tilt"] * self.damage * .02 * rng.random(n) * (self.damage > .1) * ~self.healed) * (self.tilt < 40)
        self.wind = .985 * self.wind + rng.normal(0, .17, n)
        gust = 1 + .6 * np.abs(self.wind)
        quake = active & self.is_("quake") & (since < 2)
        shake = np.where(hit, 900, 0) + np.where(quake, rng.uniform(300, 1500, n), 0) + 160 * self.show["vib"] * rng.gamma(1.2, .8, n) * np.clip(self.damage, 0, 1) ** 1.5 * ~self.healed + 45 * np.abs(self.wind) + np.where(broken, 1200, 0)
        truth = np.stack([
            self.tilt + np.where(quake, .1, 0),
            35 + shake + 2.0 * np.sqrt(np.clip(flow, 0, None)),
            np.full(n, temp_c, float),
            np.clip(np.full(n, humidity, float) + 12 * (rain > .5), 5, 100),
            flow,
            self.water_t,
            12 + 1.1 * np.sqrt(np.clip(flow, 0, None)) + (25 * self.show["turb"]) * np.log1p(self.pipe) + 14 * rain * (.4 + .3 * gust) + np.where(ringing, 90, 0) + np.where(broken, 900, 0),
            self.level + slosh,
            rain * STEP_MIN / 60,
            9.0 * (self.level + 6) * .6 + self.show["pore"] * (4 * np.log1p(self.pipe) + 6 * np.clip(self.damage, 0, 1)),
        ], 1)
        self.truth = truth
        obs = self._observe(truth, temp_c, active, broken)
        self.k += 1
        return obs

    def _observe(self, truth, temp_c, active, broken):
        rng, n = self.rng, self.n
        # slowly wandering noise plus white noise, per channel
        wander = np.array([.03, 3, .25, 2, .02, .08, 1.5, .01, 0, .5])
        white = np.array([.05, 6, .2, 1.2, .03, .05, 1.2, .012, 0, .4])
        self.ar = .97 * self.ar + rng.normal(size=self.ar.shape) * wander * .24
        obs = truth + self.ar + rng.normal(size=truth.shape) * white
        i = NAMES.index
        for c, b in self.bias.items():
            obs[:, i(c)] += b
        f = i("b_flow_m3s")
        obs[:, f] = truth[:, f] * self.gain_flow * (1 + rng.normal(0, .05, n))
        obs[:, i("c_rain_mm")] = np.floor(truth[:, i("c_rain_mm")] / .2 + rng.random(n)) * .2 * (truth[:, i("c_rain_mm")] > .02)
        for c in ("a_vibration", "a_humidity_pct", "b_flow_m3s", "b_turbidity_ntu", "c_pore_kpa"):
            obs[:, i(c)] = np.clip(obs[:, i(c)], 0, None)
        obs[:, i("a_vibration")] = np.clip(obs[:, i("a_vibration")], 0, 4095)
        obs[:, i("a_humidity_pct")] = np.clip(obs[:, i("a_humidity_pct")], 0, 100)

        faulty = active & self.is_("sensor_fault")
        rows = np.flatnonzero(faulty)
        if len(rows):
            ch = self.fault_ch[rows]
            held = self.stuck[rows]
            self.stuck[rows] = held = np.where(np.isnan(held), obs[rows, ch], held)
            drift = (self.k - self.onset[rows]) * .01 * (1 + np.abs(held)) * .3
            spike = np.where(rng.random(len(rows)) < .15, obs[rows, ch] * rng.uniform(2, 6, len(rows)) + 3, obs[rows, ch])
            kind = self.fault_kind[rows]
            obs[rows, ch] = np.select([kind == 0, kind == 1], [held, spike], obs[rows, ch] + drift)

        for s in "abc":
            day = 6 <= (self.k * STEP_MIN / 60) % 24 <= 17
            self.battery[s] = np.clip(self.battery[s] + (.16 if day else -.12 - .004 * max(-temp_c, 0)) + rng.normal(0, .05, n), 5, 100)
            lost = rng.random(n) < self.flick          # LoRa packet loss
            if s == "b":                                # the outlet station is swept away by a real breach
                lost |= broken & (self.k - self.outburst_at > 3)
            cols = [j for j, c in enumerate(NAMES) if c.startswith(s)]
            obs[np.ix_(np.flatnonzero(lost), cols)] = np.nan
        return obs

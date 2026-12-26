"""Alert stages. One implementation, used by the live stations and by the test replay in ml/."""
import math
import warnings

import numpy as np

from .simulator import NAMES

STAGES = ["calm", "watch", "warning", "outburst"]
WATCH, WARNING = .25, .75
SIGN_STEPS = 19         # three hours of readings


def combine(p24, lift, cap=WARNING - .01):
    """Slow signals (radar, weather, terrain) may raise the sensor forecast as far as a watch.

    They never lower it, and never cause a warning: in replays that only added false alarms."""
    p = min(max(float(p24), 1e-6), 1 - 1e-6)
    x = math.log(p / (1 - p)) + min(max(lift, 0.0), 1.0)
    return max(float(p24), min(1 / (1 + math.exp(-x)), cap))


def breach_signs(o):
    """o: (runs, SIGN_STEPS, channels). True where two different stations show that the dam has gone.

    Dam station: sudden tilt or sustained violent shaking. Outlet station: flood flow, or
    silence straight after high flow. Lake station: the level drops faster than the outlet allows.
    """
    c = lambda n: o[:, :, NAMES.index(n)]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = lambda v: np.nan_to_num(np.nanmedian(v, 1), nan=np.nan)
        dam = (med(c("a_tilt_deg")[:, -3:]) - med(c("a_tilt_deg")[:, :4]) > 2.5) | (med(c("a_vibration")[:, -3:]) > 900)
        flow = c("b_flow_m3s")
        outlet = (np.nansum(flow[:, -6:] > 60, 1) >= 2) | (~np.isfinite(flow[:, -4:]).any(1) & (np.nan_to_num(flow, nan=0).max(1) > 60))
        lake = med(c("c_level_m")[:, :4]) - med(c("c_level_m")[:, -3:]) > 1.2
    return dam.astype(int) + outlet + lake >= 2


class StageMachine:
    """Two readings in a row to go up, six to come down. A declared outburst stays until reset."""

    def __init__(self, p6_limit):
        self.p6_limit, self.stage, self.pending = p6_limit, "calm", 0

    def step(self, p6, combined, breached):
        """Returns the previous stage when the stage changes, otherwise None."""
        if self.stage == "outburst":
            return None
        if breached:
            return self._move("outburst")
        target = "warning" if p6 >= self.p6_limit or combined >= WARNING else "watch" if combined >= WATCH else "calm"
        up = STAGES.index(target) - STAGES.index(self.stage)
        self.pending = max(self.pending, 0) + 1 if up > 0 else min(self.pending, 0) - 1 if up < 0 else 0
        return self._move(target) if self.pending >= 2 or self.pending <= -6 else None

    def _move(self, stage):
        was, self.stage, self.pending = self.stage, stage, 0
        return was

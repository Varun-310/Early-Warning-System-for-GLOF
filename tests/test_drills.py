"""Every drill, end to end: simulator -> sensors -> model -> alert stage."""
import json
from pathlib import Path

import numpy as np
import pytest

from brim.live import Fleet

LAKE = json.loads((Path(__file__).resolve().parents[1] / "Backend/data/lakes/south-lhonak.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fleet():
    return Fleet([LAKE], lambda i: 0.0)


def run(fleet, drill, seed, steps):
    s = fleet.stations["south-lhonak"]
    s.seed = seed
    s.reset()
    if drill != "normal":
        s.twin.start(drill)
    stages = []
    for _ in range(steps):
        fleet.tick(explain=False)
        stages.append(s.stage)
        if np.isfinite(s.twin.outburst_at[0]) and s.twin.k - s.twin.outburst_at[0] > 14:
            break
    return s, stages


@pytest.mark.parametrize("drill", ["piping", "impulse_wave", "overtopping"])
def test_outburst_is_warned_then_declared(fleet, drill):
    warned = burst = 0
    for seed in range(3):
        s, stages = run(fleet, drill, seed, 420)
        at = s.twin.outburst_at[0]
        if not np.isfinite(at):
            continue
        burst += 1
        k = int(at - (s.k - len(stages)))
        assert "outburst" in stages[k:k + 12], f"{drill} seed {seed}: breach not declared within 2 h"
        assert "outburst" not in stages[:k - 1], f"{drill} seed {seed}: outburst declared before the breach"
        warned += "warning" in stages[:k] or "watch" in stages[:k]
    assert burst >= 2 and warned >= burst - 1


@pytest.mark.parametrize("drill", ["normal", "quake", "sensor_fault", "seepage_heals"])
def test_no_outburst_is_declared_when_the_dam_holds(fleet, drill):
    for seed in range(3):
        s, stages = run(fleet, drill, seed, 300)
        assert not np.isfinite(s.twin.outburst_at[0])
        assert "outburst" not in stages
        if drill == "normal":
            assert "warning" not in stages

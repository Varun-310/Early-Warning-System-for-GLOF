"""The alert rules on their own, with hand-made readings."""
import numpy as np

from brim.simulator import NAMES
from brim.stages import SIGN_STEPS, StageMachine, breach_signs, combine


def quiet():
    o = np.full((1, SIGN_STEPS, len(NAMES)), 1.0)
    o[:, :, NAMES.index("a_vibration")] = 40
    o[:, :, NAMES.index("b_flow_m3s")] = 3
    return o


def test_one_broken_station_cannot_declare_an_outburst():
    flow, tilt, vib = (NAMES.index(n) for n in ("b_flow_m3s", "a_tilt_deg", "a_vibration"))
    o = quiet()
    o[0, -5, flow], o[0, -4:, flow] = 90, np.nan
    assert not breach_signs(o)[0]
    o = quiet()
    o[0, -4:, tilt], o[0, -4:, vib] = 20, 3000
    assert not breach_signs(o)[0]


def test_two_stations_can():
    o = quiet()
    o[0, -4:, NAMES.index("a_tilt_deg")] = 20
    o[0, -4:, NAMES.index("c_level_m")] = -4
    assert breach_signs(o)[0]


def test_slow_signals_never_hide_a_warning_or_raise_one_alone():
    assert combine(.75, -2.4) == .75
    assert combine(.04, 2.4) < .25
    assert combine(.6, .5) > .6


def test_silence_is_not_a_breach_and_stages_need_two_readings():
    assert not breach_signs(np.full((1, SIGN_STEPS, len(NAMES)), np.nan))[0]
    m = StageMachine(.9)
    m.step(0, .3, False)
    assert m.stage == "calm"
    m.step(0, .3, False)
    assert m.stage == "watch"
    m.step(.95, .3, False)
    m.step(.95, .3, False)
    assert m.stage == "warning"
    m.step(0, 0, True)
    for _ in range(20):
        m.step(0, 0, False)
    assert m.stage == "outburst"


def test_slow_signals_can_reach_watch_but_never_a_warning():
    from brim.stages import WARNING, WATCH, combine
    assert combine(.2, 1) >= WATCH
    for p in (.5, .6, .7, .74):
        assert p <= combine(p, 1) < WARNING
    assert combine(.9, 1) >= .9 and abs(combine(.3, -1) - .3) < 1e-9

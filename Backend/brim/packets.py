"""Parse the LoRa text packets sent by the field stations (see Hardware/)."""
import re

NUM = r"\s*(-?\d+(?:\.\d+)?)(?![\w.])"
LIMITS = {"a_air_temp_c": (-60, 50), "a_humidity_pct": (0, 100), "a_vibration": (0, 4095), "b_water_temp_c": (-5, 40), "b_flow_m3s": (0, 30000),
          "b_turbidity_ntu": (0, 10000), "c_level_m": (-80, 40), "c_rain_mm": (0, 60), "c_pore_kpa": (0, 1000)}
FIELDS = {
    1: {"a_air_temp_c": "Temperature:", "a_humidity_pct": "Humidity:", "a_vibration": "Vibration:"},
    2: {"b_water_temp_c": "WaterTemp:", "b_flow_m3s": "FlowRate:", "b_turbidity_ntu": "Turbidity:"},
    3: {"c_level_m": "Level:", "c_rain_mm": "Rain:", "c_pore_kpa": "Pore:"},
}


def parse(text):
    m = re.search(r"Sender_([123])", text)
    if not m:
        raise ValueError("packet has no Sender_1, Sender_2 or Sender_3 tag")
    station = int(m[1])
    out = {}
    for ch, key in FIELDS[station].items():
        v = re.search(re.escape(key) + NUM, text)
        if v:
            out[ch] = float(v[1])
        elif re.search(re.escape(key) + r"\s*(?!nan)\S", text, re.I):      # "nan" is a sensor with nothing to say
            raise ValueError(f"{ch} is garbled")
    acc = [re.search(rf"Accel {a}:" + NUM, text) for a in "XYZ"]
    if all(acc):
        out["accel"] = tuple(float(a[1]) for a in acc)
    for ch, v in out.items():
        lo, hi = LIMITS.get(ch, (None, None))
        if lo is not None and not lo <= v <= hi:
            raise ValueError(f"{ch} is outside what the sensor can measure")
    if "accel" in out and not 5 <= sum(a * a for a in out["accel"]) ** .5 <= 40:
        raise ValueError("acceleration is not plausible")
    if not out:
        raise ValueError("packet has no readings")
    return station, out

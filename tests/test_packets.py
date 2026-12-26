import pytest

from brim.packets import parse


def test_all_three_stations():
    s, r = parse("Sender_1: Accel X: 0.12 m/s^2,Accel Y: 0.03 m/s^2,Accel Z: 9.79 m/s^2,Temperature: 3.1 °C,Humidity: 71 %,Vibration: 42 ADC")
    assert s == 1 and r["a_air_temp_c"] == 3.1 and r["a_vibration"] == 42 and len(r["accel"]) == 3
    assert parse("Sender_2: Lat:27.91,WaterTemp:2.4,FlowRate:3.8,Turbidity:14,Battery%:88 %")[1] == dict(b_water_temp_c=2.4, b_flow_m3s=3.8, b_turbidity_ntu=14)
    assert parse("Sender_3: Level:-0.42,Rain:0.2,Pore:36.1,Battery%:91 %")[1] == dict(c_level_m=-.42, c_rain_mm=.2, c_pore_kpa=36.1)


def test_a_dead_sensor_is_missing_not_zero():
    assert parse("Sender_1: Temperature: nan °C,Humidity: 71 %")[1] == dict(a_humidity_pct=71)


@pytest.mark.parametrize("text", ["", "hello", "Sender_2: ", "Sender_2: FlowRate:9e9", "Sender_2: FlowRate:7.2.5", "Sender_2: FlowRate:99999", "Sender_3: Level:x"])
def test_damaged_packets_are_refused(text):
    with pytest.raises(ValueError):
        parse(text)

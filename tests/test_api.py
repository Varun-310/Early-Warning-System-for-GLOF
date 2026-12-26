import math
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from brim import alerts
from brim.app import app


@pytest.fixture(scope="module")
def api():
    with TestClient(app) as c:
        yield c


def test_every_lake_answers(api):
    lakes = api.get("/api/lakes").json()
    assert lakes[0]["id"] == "south-lhonak"
    for l in lakes:
        live = api.get(f"/api/live/{l['id']}").json()
        assert 0 <= live["risk"] <= 1 and len(live["channels"]) == 10
        f = api.get(f"/api/flood/{l['id']}").json()
        assert f["minutes"] == sorted(f["minutes"]) and f["peak_m3s"] > 0
    assert api.get("/api/live/nowhere").status_code == 404


def test_flood_grows_with_released_water(api):
    a, b = (api.get(f"/api/flood/imja?released={r}").json() for r in (.2, .9))
    assert b["peak_m3s"] > a["peak_m3s"] and b["minutes"][-1] < a["minutes"][-1]
    assert api.get("/api/flood/imja?released=3").status_code == 422


PACKET = "Sender_2: Lat:27.9,Lon:88.2,Alt:5200,Accel X: 0.1 m/s^2,Accel Y: 0 m/s^2,Accel Z: 9.8 m/s^2,WaterTemp:2.5,FlowRate:7.25,Voltage:3.9,Battery%:80 %"


def test_field_data_is_off_without_a_key(api, monkeypatch):
    monkeypatch.delenv("BRIM_KEY", raising=False)
    assert api.post("/api/ingest/shako-cho", content=PACKET).status_code == 403


def test_field_packet_replaces_simulated_reading(api, monkeypatch):
    monkeypatch.setenv("BRIM_KEY", "test-only")
    good = {"X-Brim-Key": "test-only"}
    assert api.post("/api/ingest/shako-cho", content=PACKET).status_code == 401
    r = api.post("/api/ingest/shako-cho", content=PACKET, headers=good)
    assert r.status_code == 200 and r.json()["using"]["b_flow_m3s"] == 7.25
    assert api.get("/api/live/shako-cho").json()["hardware"]["b_flow_m3s"] is True
    assert api.post("/api/ingest/shako-cho", content="hello", headers=good).status_code == 422
    assert api.post("/api/ingest/shako-cho", content=PACKET.replace("7.25", "9e9"), headers=good).status_code == 422


def _km(a, b):
    return math.hypot((a[0] - b[0]) * 111, (a[1] - b[1]) * 111 * math.cos(math.radians(a[0])))


def test_cap_covers_the_lake_and_every_settlement(api):
    ns = {"c": "urn:oasis:names:tc:emergency:cap:1.2"}
    for l in api.get("/api/lakes").json():
        x = ET.fromstring(api.get(f"/api/alerts/{l['id']}/cap.xml?stage=outburst").content)
        assert x.find("c:status", ns).text == "Exercise"
        assert x.find("c:sent", ns).text.endswith("-00:00")
        assert [i.find("c:language", ns).text for i in x.findall("c:info", ns)] == ["en", "hi", "ne"]
        rings = [c.text.split() for c in x.find("c:info", ns).findall(".//c:circle", ns)]
        rings = [(tuple(map(float, c.split(","))), float(r)) for c, r in rings]
        lake = api.get(f"/api/lakes/{l['id']}").json()
        points = [(lake["lat"], lake["lon"])] + [(p["lat"], p["lon"]) for p in lake["places"]]
        for p in points:
            assert any(_km(p, c) <= r for c, r in rings), (l["id"], p)
    assert api.get("/api/alerts/south-lhonak/message?stage=calm").status_code == 422


def test_arrival_times_count_down():
    lake = dict(name="Test")
    places = [dict(name="Near", minutes=30), dict(name="Far", minutes=200)]
    m = alerts.messages(lake, "outburst", places, elapsed=100)["en"]
    assert "Near: water may already be there" in m and "Far: water may arrive in about 100 minutes" in m
    assert "if the lake bursts" in alerts.messages(lake, "warning", places)["en"]
    assert all(t.startswith(("EXERCISE", "अभ्यास")) for t in alerts.messages(lake, "watch", places).values())


def test_only_built_pages_are_served(api):
    for path in ("//host/share/a", "/..%5C..%5Crun.py", "/%5C%5Chost%5Cshare"):
        assert "<div id=\"root\">" in api.get(path).text


def test_every_place_has_a_consistent_time_to_spare(api):
    for lake in api.get("/api/lakes").json():
        for p in api.get(f"/api/flood/{lake['id']}?released=0.6").json()["places"]:
            if p.get("walk_min") is not None:
                assert abs(p["spare_min"] - (p["minutes"] - p["walk_min"])) < 1.01, (lake["id"], p["name"])


def test_scene_files_are_served_for_every_lake(api):
    for lake in api.get("/api/lakes").json():
        meta = api.get(f"/scene/{lake['id']}.json").json()
        assert len(api.get(f"/scene/{lake['id']}.bin").content) == 2 * meta["n"] ** 2
        assert api.get(f"/scene/{lake['id']}.jpg").status_code == 200


def test_radar_passes_have_their_pictures(api):
    for lake in api.get("/api/lakes").json():
        r = api.get(f"/api/radar/{lake['id']}")
        if r.status_code == 200:
            assert all(api.get(p["img"]).status_code == 200 for p in r.json()["series"])


def test_only_the_operator_can_change_the_clock_or_start_drills(api, monkeypatch):
    far = {"X-Forwarded-For": "203.0.113.9"}
    assert api.post("/api/speed", json={"speed": 1}, headers=far).status_code == 403
    assert api.post("/api/live/south-lhonak/drill", json={"scenario": "normal"}, headers=far).status_code == 403
    monkeypatch.setenv("BRIM_KEY", "test-only")
    assert api.post("/api/speed", json={"speed": 1}, headers={**far, "X-Brim-Key": "wrong"}).status_code == 403
    assert api.post("/api/speed", json={"speed": 1}, headers={**far, "X-Brim-Key": "test-only"}).status_code == 200


def test_reading_lakes_while_a_drill_starts(api):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as pool:
        starts = [pool.submit(api.post, "/api/live/imja/drill", json={"scenario": "normal"}) for _ in range(15)]
        reads = [pool.submit(api.get, "/api/lakes") for _ in range(120)]
    assert all(f.result().status_code == 200 for f in starts + reads)

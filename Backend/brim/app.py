"""Brim API: glacial lake outburst prediction for eight Himalayan lakes."""
import json
import logging
import os
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import alerts, packets
from .flood import route
from .live import DRILLS, Fleet
from .simulator import CHANNELS, NAMES, STATION, STEP_MIN
from .stages import STAGES
from .weather import WeatherModel

log = logging.getLogger("brim")
BASE = Path(__file__).resolve().parents[1]
DATA, MODELS = BASE / "data", BASE / "models"
ORDER = ["south-lhonak", "shako-cho", "gepang-gath", "imja", "lower-barun", "tsho-rolpa", "thulagi", "thorthormi"]
LAKES = {i: json.loads((DATA / "lakes" / f"{i}.json").read_text(encoding="utf-8")) for i in ORDER if (DATA / "lakes" / f"{i}.json").exists()}


def _load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


RADAR = _load(DATA / "radar.json") or {}
SUSC = _load(DATA / "susceptibility.json") or {}
weather = WeatherModel()


def factors(lake_id):
    """Log-odds from the slower signals. stages.combine caps their sum and never lets them lower the forecast."""
    out = {"radar": 0.0, "weather": 0.0, "terrain": 0.0}
    r = RADAR.get(lake_id)
    if r and r.get("series") and (date.today() - date.fromisoformat(r["series"][-1]["day"])).days <= 14:      # the model looks 14 days ahead
        out["radar"] = float(np.clip(r["series"][-1]["lift"], -1, 1))
    w = weather.cache.get(lake_id)
    if w:
        out["weather"] = float(np.clip(w[1]["now"]["lift"], -.7, .7))
    s = SUSC.get(lake_id)
    if s:
        out["terrain"] = float(np.clip(s["lift"], -.7, .7))
    return out


fleet = None


def _warm():
    for lake in LAKES.values():
        try:
            weather.outlook(lake)
        except Exception as e:                      # offline is fine: the weather page says so
            log.warning("weather for %s not available: %s", lake["name"], e)
            return


@asynccontextmanager
async def lifespan(app):
    global fleet
    fleet = Fleet(list(LAKES.values()), lambda i: sum(factors(i).values()))
    threading.Thread(target=fleet.loop, daemon=True).start()
    threading.Thread(target=_warm, daemon=True).start()
    yield
    fleet.running = False


LOCAL = {"127.0.0.1", "::1", "testclient"}
app = FastAPI(title="Brim", version="3.0.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers.update({"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"})
    return r


def operator(request: Request):
    """Drills and the clock change what everyone sees: only this computer, or a caller with the key, may use them."""
    key = os.environ.get("BRIM_KEY", "")
    proxied = "x-forwarded-for" in request.headers or "forwarded" in request.headers
    if request.client and request.client.host in LOCAL and not proxied:
        return
    if not key or not secrets.compare_digest(request.headers.get("x-brim-key", "").encode(), key.encode()):
        raise HTTPException(403, "Drills and speed can only be changed on the Brim computer")


def lake_or_404(i):
    if i not in LAKES:
        raise HTTPException(404, "Unknown lake")
    return LAKES[i]


def arrivals(lake, released=0.6):
    p = np.array(lake["path"])
    r = route(p[:, 2], p[:, 3], lake["area_2023_m2"], released)
    places = [{**t, "minutes": round(float(np.interp(t["km"], p[:, 2], r["minutes"]))), "peak_m3s": round(float(np.interp(t["km"], p[:, 2], r["q"])))}
              for t in lake["places"]]
    for q in places:
        # Minutes to spare once people hear the warning, if it only goes out when the dam breaks.
        q["spare_min"] = None if q.get("walk_min") is None else q["minutes"] - q["walk_min"]
    return r, places


@app.get("/api/lakes")
def lakes():
    out = []
    for i, l in LAKES.items():
        s = fleet.stations[i]
        with s.lock:                # a drill rebuilds the station, so never read it halfway
            stage, risk = s.stage, s.risk[-1][0]
        out.append(dict(id=i, name=l["name"], region=l["region"], country=l["country"], lat=l["lat"], lon=l["lon"], elevation=l["elevation"],
                        area_2016_m2=l["area_2016_m2"], area_2023_m2=l["area_2023_m2"], volume_m3=l["volume_m3"], stage=stage, risk=risk,
                        susceptibility=SUSC.get(i)))
    return out


@app.get("/api/lakes/{lake_id}")
def lake(lake_id: str):
    return lake_or_404(lake_id)


def clean(v, d=3):
    return None if v is None or not np.isfinite(v) else round(float(v), d)


@app.get("/api/live/{lake_id}")
def live(lake_id: str):
    lake = lake_or_404(lake_id)
    s = fleet.stations[lake_id]
    with s.lock:
        obs = np.array(list(s.obs)[-HISTORY_OUT:])
        risk = list(s.risk)[-HISTORY_OUT:]
        since = (s.k - s.burst_seen) * STEP_MIN if s.burst_seen is not None else None
        r, places = arrivals(lake)
        out = dict(lake=lake_id, clock=s.clock.isoformat(), step_minutes=STEP_MIN, speed=fleet.speed, stage=s.stage, scenario=s.scenario,
                   risk=risk[-1][0], p6=risk[-1][1], p24=risk[-1][2], threshold=fleet.model.threshold, risk_series=[x[0] for x in risk],
                   factors=factors(lake_id), why=s.why[:6], crest_m=round(s.crest, 2), outburst_minutes=since,
                   true_flow=round(float(s.twin.truth[0, NAMES.index("b_flow_m3s")]), 1),
                   battery={k: round(float(v[0])) for k, v in s.twin.battery.items()}, hardware=s.field(),
                   channels={c: dict(label=CHANNELS[c], station=STATION[c[0]], now=clean(np.nanmedian(obs[-3:, j]) if np.isfinite(obs[-3:, j]).any() else np.nan),
                                     series=[clean(v) for v in obs[:, j]]) for j, c in enumerate(NAMES)},
                   places=places, peak_m3s=round(r["peak_m3s"]))
    return out


HISTORY_OUT = 144


class Drill(BaseModel):
    scenario: str


@app.post("/api/live/{lake_id}/drill", dependencies=[Depends(operator)])
def drill(lake_id: str, body: Drill):
    lake_or_404(lake_id)
    if body.scenario not in DRILLS:
        raise HTTPException(422, "Unknown drill")
    s = fleet.stations[lake_id]
    with s.lock:
        s.reset()
        for _ in range(20):
            s.risk.append((.01, .01, .01))
        s.scenario = body.scenario
        if body.scenario != "normal":
            s.twin.start(body.scenario)
    return {"ok": True}


class Speed(BaseModel):
    speed: float = Field(ge=0, le=8)


@app.post("/api/speed", dependencies=[Depends(operator)])
def speed(body: Speed):
    fleet.speed = body.speed
    return {"speed": fleet.speed}


@app.get("/api/drills")
def drills():
    return DRILLS


@app.get("/api/flood/{lake_id}")
def flood(lake_id: str, released: float = 0.6):
    if not 0.05 <= released <= 1:
        raise HTTPException(422, "released must be between 0.05 and 1")
    lake = lake_or_404(lake_id)
    r, places = arrivals(lake, released)
    return dict(volume_m3=round(r["volume_m3"]), peak_m3s=round(r["peak_m3s"]), places=places, minutes=[round(float(v), 1) for v in r["minutes"]],
                q=[round(float(v)) for v in r["q"]], speed=[round(float(v), 1) for v in r["speed"]])


@app.get("/api/radar/{lake_id}")
def radar(lake_id: str):
    lake_or_404(lake_id)
    if lake_id not in RADAR:
        raise HTTPException(404, "No radar sequence has been processed for this lake")
    return RADAR[lake_id]


@app.get("/api/weather/{lake_id}")
def weather_for(lake_id: str):
    try:
        return weather.outlook(lake_or_404(lake_id))
    except HTTPException:
        raise
    except Exception as e:
        log.warning("weather: %s", e)
        raise HTTPException(503, "The weather service cannot be reached right now")


@app.get("/api/evidence")
def evidence():
    names = ["sensor", "sar", "sar_water", "weather", "susceptibility"]
    return {n: _load(MODELS / f"{n}_report.json") for n in names}


@app.get("/api/alerts")
def alert_log():
    rows = [r for s in fleet.stations.values() for r in list(s.log)]
    return sorted(rows, key=lambda r: r["at"], reverse=True)[:100]


@app.get("/api/alerts/{lake_id}/message")
def alert_message(lake_id: str, stage: str = "warning"):
    if stage not in STAGES[1:]:
        raise HTTPException(422, "stage must be watch, warning or outburst")
    lake = lake_or_404(lake_id)
    _, places = arrivals(lake)
    s = fleet.stations[lake_id]
    with s.lock:
        elapsed = (s.k - s.burst_seen) * STEP_MIN if stage == "outburst" and s.burst_seen is not None else 0
    return dict(messages=alerts.messages(lake, stage, places, elapsed), cap=alerts.cap(lake, stage, places, elapsed), elapsed=elapsed)


@app.get("/api/alerts/{lake_id}/cap.xml")
def alert_cap(lake_id: str, stage: str = "warning"):
    doc = alert_message(lake_id, stage)["cap"]
    return Response(doc, media_type="application/cap+xml", headers={"Content-Disposition": f'attachment; filename="{lake_id}-{stage}.cap.xml"'})


@app.post("/api/ingest/{lake_id}")
async def ingest(lake_id: str, request: Request):
    """Accepts the text packet from the LoRa gateway. From then on that channel shows only real data."""
    lake_or_404(lake_id)
    key = os.environ.get("BRIM_KEY", "")
    if not key:
        raise HTTPException(403, "Field data is off. Set BRIM_KEY on the server and in the gateway to turn it on")
    if not secrets.compare_digest(request.headers.get("x-brim-key", "").encode(), key.encode()):
        raise HTTPException(401, "Wrong or missing X-Brim-Key")
    body = await request.body()
    if len(body) > 2000:
        raise HTTPException(413, "Packet too long")
    try:
        station, readings = packets.parse(body.decode("utf-8", "replace"))
    except ValueError as e:
        raise HTTPException(422, str(e))
    s = fleet.stations[lake_id]
    with s.lock:
        return {"station": station, "using": s.ingest(readings, station)}


DIST = BASE.parent / "Frontend" / "brim" / "dist"
if (DATA / "scene").exists():
    app.mount("/scene", StaticFiles(directory=DATA / "scene"), name="scene")
if (DATA / "radar").exists():
    app.mount("/radar", StaticFiles(directory=DATA / "radar"), name="radar")
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    PAGES = {f.name: f for f in DIST.iterdir() if f.is_file()}         # only these exact names are ever served

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        return FileResponse(PAGES.get(path, DIST / "index.html"))

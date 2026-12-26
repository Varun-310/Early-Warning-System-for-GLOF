# Brim

**Outburst prediction for glacial lakes. The warning before the water.**

Brim watches eight Himalayan lakes and answers two questions: how likely is this lake to burst, and how long do people downstream have? The brim is the edge of a full lake. Brim aims to warn people while there is still time to leave.

![Brim during a leak drill: 86% risk at South Lhonak, the lake shown in orange](docs/images/warning.jpg)

> Research prototype, not an official warning service. Station readings are simulated. Radar, weather, terrain and outburst records are real.

## What is new

This is a full rebuild of the first version, made for Smart India Hackathon 2024 (SIH1650).

| | First version | Brim |
| --- | --- | --- |
| Question | Is there a lake, and is a flood likely? | When will this lake burst, and who can still get out? |
| Forecast | One model on live readings | Risk for the next 6 and 24 hours, from four signals, with the reasons shown |
| Radar | Classified one picture at a time | Compares the last four Sentinel-1 passes with the weeks before real outbursts |
| Sensors | Readings moved up and down at random | A physical model of the lake and dam feeds ten sensors on three stations, ready to take real readings |
| Downstream | A link to one safe place | When water reaches each town, how long the walk to safety takes, and the time left |
| Warnings | SMS through Twilio | Ready messages in English, Hindi and Nepali, and a standard alert file (CAP 1.2). Nothing is sent automatically |
| Practice | None | Six drills, from a leaking dam to a faulty sensor |
| Proof | One accuracy figure, printed during training | Every score is published, and tested on lakes, years or runs the models never saw |
| Interface | Separate dashboard pages | A 3D view of the real terrain, and one app on one port |
| Setup | Five services running together | One app, one command |

## A look inside

### Overview
The risk now, the last 24 hours, and the lake itself. The lake takes the colour of the danger.

![Overview of South Lhonak on a calm day](docs/images/overview.jpg)

### Radar
Real Sentinel-1 images laid over the terrain. The bars show the outburst odds at each pass.

![Radar pass of 25 September 2023 over South Lhonak](docs/images/radar.jpg)

### Sensors
A floating station, a dam station and an outlet station, reporting every 10 minutes.

![The floating station with its lake level graph](docs/images/sensors.jpg)

### Flood path
The river from the lake to the towns, with real heights. Water needs about 1 h 03 to reach Lachen. The walk to safety takes 9 minutes.

![The flood running down the valley, with arrival times by town](docs/images/flood.jpg)

### Alerts
A message people can act on, in three languages, and who should get it.

![Public warning message and the four alert stages](docs/images/alerts.jpg)

### Results
One square for every test run, including the false alarms.

![Test results: 175 of 175 simulated outbursts warned, 72 of 425 quiet runs with a false alarm](docs/images/results.jpg)

## How far can you trust it?

**Short answer:** Brim gives hours of notice in simulation. It is not yet proven in the field, and no real dam station has fed it.

| Part | Trust today | Why |
| --- | --- | --- |
| Sensor forecast | Strong, but only in simulation | Warned before 175 of 175 test outbursts. It has never seen a real station |
| Terrain, radar, weather | Modest, on real outbursts | AUROC 0.730, 0.615 and 0.613. Better than chance, not enough to warn on alone, so Brim never lets them |
| Flood arrival times | Rough, and early on purpose | Formula based, scaled to one real event: the 2023 South Lhonak flood |

AUROC is the chance that a model ranks a real case above an ordinary one. 0.5 is a coin toss and 1.0 is perfect.

### Proof 1: warnings on simulated events

600 test runs of 11 days each, using weather from 2023 to 2025 that the model never saw.

![Brim warned before 175 of 175 outbursts, plain limits before 81. False alarms: 72 of 425 against 97 of 425](docs/images/chart-warnings.png)

| How the dam failed | Warned | Typical notice | Shortest tenth |
| --- | --- | --- | --- |
| Water over the crest | 23 of 23 | 19.7 h | 15.2 h |
| Leak through the dam | 97 of 97 | 10.2 h | 4.3 h |
| Avalanche wave | 55 of 55 | 3.2 h | 1.5 h |

- "Plain limits" is a fixed alarm on lake level and dam tilt, run on the same events.
- All 175 warnings began after the trouble started, so none was a lucky alarm that was already on.
- 51 of the 72 false alarms were leaks that later sealed themselves.
- Brim never declared an outburst that had not happened. It confirmed 173 of the 175 that did.

### Proof 2: the percentages mean what they say

When Brim says 70%, an outburst followed about 75 to 78% of the time in the simulated test years.

![Forecast risk against how often an outburst followed, close to the diagonal](docs/images/chart-calibration.png)

| Sensor model | AUROC | Average precision | Base rate | Brier score |
| --- | --- | --- | --- | --- |
| Outburst within 6 hours | 0.916 | 0.782 | 0.019 | 0.007 |
| Outburst within 24 hours | 0.775 | 0.511 | 0.074 | 0.046 |

The 24 hour score is lower because many failures give no sign a full day ahead. An avalanche wave starts without notice.

### Proof 3: skill on real outbursts

Each place was tested by a model that had not trained on it.

![Terrain 0.730, radar 0.615, weather 0.613, with 95% intervals and two radar checks near chance](docs/images/chart-real-outbursts.png)

| Signal | Real outbursts | AUROC | 95% interval |
| --- | --- | --- | --- |
| Lake and terrain | 192 | 0.730 | 0.695 to 0.762 |
| Radar | 155 | 0.615 | 0.557 to 0.678 |
| Weather | 497 | 0.613 | 0.586 to 0.639 |

- The tenth of lakes that terrain ranks highest holds 34% of the lakes with a recorded outburst.
- Two checks show the radar model learns something real: lake size alone scores 0.529, and shuffled answers score 0.521.
- The radar step that outlines open water overlaps mapped lakes by 0.675 (IoU) on 25 test images. A plain darkness limit reaches 0.284.
- Letting these three trigger warnings raised false alarms from 72 to 105 and caught nothing extra. That is why they can only raise a lake to Watch.

The full numbers are in [`Backend/models`](Backend/models), and `python ml/readme_charts.py` redraws the charts from them.

## The models

Every model is a set of gradient-boosted decision trees (XGBoost).

| Model | Predicts | Inputs | Trained on | Tested on |
| --- | --- | --- | --- | --- |
| Sensors (two models) | Outburst within 6 h and within 24 h | 125 features from ten sensors: averages, trends and peaks over 1, 6 and 24 h, plus signs of seepage and missing water | Simulated runs from a physical model of a lake and its dam, driven by real 2012 to 2020 weather. 75,624 samples | 30,818 samples from 2023 to 2025. Tuned on 2021 and 2022 |
| Radar water | Open water, pixel by pixel | 17 features: brightness in both radar channels, texture, slope and position in the terrain | 77 Sentinel-1 images with mapped lakes | 25 other images |
| Radar change | Outburst within 14 days | 21 features from up to four passes: lake size, brightness, roughness and surface change | 451 image sequences at 167 places, 155 of them before a real outburst | Places left out, in turn |
| Weather | Is this like the month before past outbursts? | 14 features: heat, thaw, rain and snow over 1 to 30 days | 497 outbursts, each against the same place and season in six other years. 3,479 windows | Places left out, in turn |
| Terrain | Is this the kind of lake that bursts? | 9 features: size, shape, height, slopes above, drop below and nearby lakes | 9,027 lakes, 192 with a recorded outburst | Map tiles left out, in turn |

## The data

### What Brim learns from

| Data | Source | Used for |
| --- | --- | --- |
| Sentinel-1 radar images (RTC, VV and VH) | Copernicus, through [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com) | Both radar models and the radar view |
| ERA5 hourly and daily weather | [Open-Meteo](https://open-meteo.com) | The weather model, and the weather inside the simulator |
| Copernicus GLO-30 height model | Planetary Computer | The terrain model, the flood path, the walk to safety and the 3D view |
| Sentinel-2 colour images | Planetary Computer | The colour of the 3D view |
| Glacial lake outlines | [Kumar and Vijay](https://doi.org/10.5281/zenodo.17948783) | The terrain and water models, and lake growth |
| Dated outbursts | [HMAGLOFDB](https://doi.org/10.5194/essd-15-3941-2023) and the [GLOF Database v4.2](https://doi.org/10.5281/zenodo.23370149) | The real answers for the radar, weather and terrain models |
| Towns and villages | [OpenStreetMap](https://www.openstreetmap.org) | Who is in the way of the water |

### What Brim needs to run at a lake

| Source | Reading | How often |
| --- | --- | --- |
| Floating station | Lake level, water pressure inside the dam, rain | 10 minutes |
| Dam station | Tilt, vibration, air temperature, humidity | 10 minutes |
| Outlet station | Water leaving the lake, murkiness, water temperature | 10 minutes |
| Sentinel-1 | A radar pass | About 12 days |
| Weather service | Temperature, rain and snow | Daily |
| Survey, once | Lake outline, dam crest height, terrain | Once |

The station readings are simulated today. The radar images in the app are a replay of real passes, not a live feed.

## Run it

You need Python 3.11 or newer and Node.js 20 or newer.

```
git clone https://github.com/Varun-310/Early-Warning-System-for-GLOF.git
cd Early-Warning-System-for-GLOF
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
python run.py
```

Open http://localhost:8000. On Windows, `start.bat` does the setup and starts Brim. On Linux or macOS, use `.venv/bin/python` in the install step.

To see a warning, press **Run a drill** and choose the leaking dam. Set the speed to 4×.

## How the forecast is made

Four signals feed one forecast for each lake:

1. **Sensors:** will the dam fail within 6 or 24 hours?
2. **Radar:** do the latest passes look like the two weeks before an outburst?
3. **Weather:** is this the kind of month that has come before outbursts?
4. **Terrain:** is this the kind of lake that has burst before?

The sensor forecast leads. The other three can raise a lake to Watch. They can never lower the forecast or cause a Warning. An outburst is only declared when two different stations agree. If the stations go silent, the lake shows "No data", not "Calm".

## Known limits

- The sensor model has only seen simulated stations. Its scores will drop on field data until it is retrained. Its percentages reflect the simulator's mix of events, not how rare outbursts are.
- Outburst records are incomplete. Some "quiet" radar periods may hide an unrecorded event. Most radar examples are ice-dammed lakes outside the Himalaya.
- Flood arrival times come from empirical formulas and a 30 m elevation model. Peak flow is scaled to the highest published estimate of the 2023 South Lhonak flood, so times err early. That is one event. Evacuation planning needs a hydraulic model.
- The radar model did not foresee the 2023 South Lhonak outburst. Its skill across all lakes is modest.
- Dam crest heights are assumed, not surveyed.
- The Hindi and Nepali warnings need checking by native speakers.

## Layout

```
Backend/brim/      simulator, features, models, flood routing, alerts, API
Backend/models/    trained models and their test reports
Backend/data/      lake catalogue, radar replays, 3D terrain
docs/images/       screenshots and result charts
Frontend/brim/     React interface
Hardware/          LoRa gateway firmware and packet format
ml/                downloads and training
tests/             every drill end to end, and the API
```

## Built with

Python, FastAPI, XGBoost and NumPy on the server. React, Vite and three.js in the browser. ESP32 and LoRa for the gateway.

## Connect real stations

Copy `Hardware/receiver/secrets.example.h` to `secrets.h`, fill in your network, and set the same `BRIM_KEY` on the server and in the gateway. Field readings then replace the simulated ones, channel by channel. Without the key, the server refuses field data.

## Rebuild the models

```
python ml/fetch.py                       lake outlines and outburst records
python ml/fetch_weather.py               ERA5 windows and the hourly record
python ml/build_sar_chips.py             radar chips for the water stage
python ml/build_sar_events.py            radar sequences before outbursts (hours, resumable)
python ml/train_water.py
python ml/train_sar.py
python ml/train_weather.py
python ml/train_sensor.py
python ml/train_sensor.py --lift         alarm test with the other three signals added
python ml/check_early_alarms.py          checks that warnings began after the trouble did
python ml/build_lakes.py
python ml/build_escape.py                walking time to safe ground
python ml/build_scene.py --terrain       3D terrain
python ml/build_scene.py --colour        Sentinel-2 colour for the 3D terrain
python ml/train_susceptibility.py
python ml/build_radar_cases.py --fetch
python ml/build_radar_cases.py
python ml/readme_charts.py               the charts on this page
```

Tests: `python -m pytest`

## Data and credits

- Sentinel-1 RTC, Sentinel-2 L2A and Copernicus GLO-30, through Microsoft Planetary Computer. Contains modified Copernicus Sentinel data. Copernicus DEM: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved.
- Glacial lakes of High Mountain Asia: Kumar and Vijay, [10.5281/zenodo.17948783](https://doi.org/10.5281/zenodo.17948783), CC BY 4.0
- HMAGLOFDB: Shrestha et al. 2023, [10.5194/essd-15-3941-2023](https://doi.org/10.5194/essd-15-3941-2023), CC BY 4.0
- Glacial Lake Outburst Flood Database v4.2: [10.5281/zenodo.23370149](https://doi.org/10.5281/zenodo.23370149), CC BY 4.0
- ERA5 weather and forecasts: [Open-Meteo](https://open-meteo.com), CC BY 4.0
- Settlements: OpenStreetMap contributors, ODbL
- Typefaces: Red Hat Display and Red Hat Text by Red Hat, Anek Devanagari by Ek Type, OFL
- 3D: three.js, MIT

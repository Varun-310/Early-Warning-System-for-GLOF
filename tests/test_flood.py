"""The flood estimate against published reconstructions of South Lhonak, 3 October 2023."""
import json
from pathlib import Path

import numpy as np

from brim.flood import peak_flow, route

LAKE = json.loads((Path(__file__).parents[1] / "Backend/data/lakes/south-lhonak.json").read_text(encoding="utf-8"))


def test_peak_is_within_published_range():
    assert 12_000 < peak_flow(50e6) < 19_000


def test_chungthang_flow_and_arrival_are_on_the_safe_side():
    from brim.flood import lake_volume
    path = np.array(LAKE["path"])
    area = LAKE["area_2023_m2"]
    f = route(path[:, 2], path[:, 3], area, 50e6 / lake_volume(area))
    town = next(p for p in LAKE["places"] if p["name"] == "Chungthang")
    i = np.abs(path[:, 2] - town["km"]).argmin()
    print(f["q"][i], f["minutes"][i])
    assert 5_500 < f["q"][i] < 11_000          # reconstructed: about 7,400
    assert 45 < f["minutes"][i] < 110          # the dam there was lost about 1.5 to 2 hours after the breach

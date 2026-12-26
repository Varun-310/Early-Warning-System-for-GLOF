"""How big an outburst could be and when it reaches people downstream.

Published empirical relations, meant for screening and drills, not for design:
  volume    Huggel et al. 2002    V  = 0.104 * A^1.42
  peak      Evans 1986            Qp = 0.72 * V^0.53, times PEAK_SCALE
  speed     Rickenmann 1999       v  = 2.1 * Q^0.33 * S^0.33
"""
import numpy as np

# Evans' line runs through the middle of old dam failures. For the 50 million m3 released at South Lhonak
# in 2023 it gives 8,700 m3/s; reconstructions give 12,600 to 18,000. Scaled to the highest of these,
# because a peak that is too low makes the water look later than it is.
PEAK_SCALE = 2.1


def lake_volume(area_m2):
    return 0.104 * float(area_m2) ** 1.42


def peak_flow(volume_m3):
    return PEAK_SCALE * 0.72 * float(volume_m3) ** 0.53


def route(km, elev, area_m2, released=0.6):
    """Peak flow, front speed and arrival time along a river profile."""
    km, elev = np.asarray(km, float), np.minimum.accumulate(np.asarray(elev, float))
    volume = lake_volume(area_m2) * released
    q0 = peak_flow(volume)
    q = q0 * np.exp(-km / 90)                                     # valley storage lowers the peak
    x = np.linspace(km[0], km[-1], len(km))
    smooth = np.interp(km, x, np.convolve(np.pad(np.interp(x, km, elev), 6, mode="edge"), np.ones(13) / 13, "valid"))
    slope = np.clip(-np.gradient(smooth, km * 1000), 0.004, 0.25)
    speed = np.clip(2.1 * q ** 0.33 * slope ** 0.33, 2, 14)
    minutes = np.concatenate([[0], np.cumsum(np.diff(km) * 1000 / ((speed[1:] + speed[:-1]) / 2) / 60)])
    return dict(volume_m3=volume, peak_m3s=q0, q=q, speed=speed, minutes=minutes)

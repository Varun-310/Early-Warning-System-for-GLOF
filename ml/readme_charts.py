"""Draws the README's result charts straight from the saved test reports: python ml/readme_charts.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/images"
read = lambda n: json.loads((ROOT / f"Backend/models/{n}_report.json").read_text())
INK, ICE, DIM, LINE, WATER, SKY, ORANGE = "#08131f", "#f2f6fc", "#a9b8cd", "#22344a", "#4fe3cf", "#7fb0ff", "#ff8b2e"
have = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({"font.family": next((f for f in ("Red Hat Text", "Segoe UI", "DejaVu Sans") if f in have), "sans-serif"), "font.size": 13, "text.color": ICE, "axes.labelcolor": DIM, "xtick.color": DIM, "ytick.color": ICE,
                     "figure.facecolor": INK, "axes.facecolor": INK, "axes.edgecolor": LINE, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 160})


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", pad_inches=.35)
    plt.close(fig)


def warnings(a):
    fixed = a["fixed_threshold_rule"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 2.9), gridspec_kw={"wspace": .72})
    for ax, title, n, got, col in ((axes[0], "Outbursts warned in time", a["outbursts"], (a["caught"], fixed["caught"]), WATER), (axes[1], "Quiet runs with a false alarm", a["quiet_runs"], (a["quiet_runs_with_false_alarm"], fixed["false_alarm_runs"]), ORANGE)):
        ax.barh([1, 0], [n, n], height=.42, color=LINE)
        ax.barh([1, 0], got, height=.42, color=col)
        for y, v in zip((1, 0), got):
            ax.text(n * 1.02, y, f"{v} of {n}", va="center", fontsize=14)
        ax.set_yticks([1, 0], ["Brim", "Plain limits"]); ax.set_xticks([]); ax.set_ylim(-.5, 1.5); ax.set_title(title, loc="left", fontsize=15, pad=12)
        ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
    save(fig, "chart-warnings")


def calibration(s):
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    ax.plot([0, 100], [0, 100], ls=(0, (1, 4)), color=DIM)
    for h, c, y in (("6h", WATER, 62), ("24h", SKY, 50)):
        r = s[h]["reliability"]
        ax.plot([q["predicted"] * 100 for q in r], [q["observed"] * 100 for q in r], "-o", color=c, lw=2.2, ms=8, mec=INK, mew=1.6, label=f"within {h[:-1]} hours")
    ax.set(xlabel="Forecast risk, %", ylabel="How often it burst, %", xlim=(0, 101), ylim=(0, 101)); ax.tick_params(length=0); ax.grid(color=LINE, lw=.8); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left"); ax.set_title("Does 50% mean 50%? On the dotted line, yes", loc="left", fontsize=15, pad=14)
    save(fig, "chart-calibration")


def real(t, r, w):
    rows = [("Lake and terrain", t["auroc"], t["ci95"]), ("Radar", r["auroc"], r["ci95"]), ("Weather", w["auroc"], w["ci95"]), ("Radar check: lake size alone", r["area_only_auroc"], None), ("Radar check: shuffled answers", r["shuffled_label_auroc"], None)]
    fig, ax = plt.subplots(figsize=(10.5, 4))
    for i, (n, v, ci) in enumerate(rows):
        y = len(rows) - i
        if ci:
            ax.plot(ci, [y, y], color=WATER, lw=9, alpha=.32, solid_capstyle="round")
        ax.plot(v, y, "o" if ci else "D", color=WATER if ci else DIM, ms=11 if ci else 8)
        ax.text((ci[1] if ci else v) + .014, y, f"{v:.3f}", va="center", fontsize=14)
    ax.axvline(.5, color=DIM, ls=(0, (1, 4))); ax.text(.503, len(rows) + .62, "coin toss", color=DIM, fontsize=12)
    ax.set_yticks(range(len(rows), 0, -1), [q[0] for q in rows]); ax.set(xlim=(.48, .85), ylim=(.4, len(rows) + .9), xlabel="AUROC on places left out of training. Bars show the 95% interval"); ax.tick_params(length=0); ax.spines["left"].set_visible(False)
    ax.set_title("Skill on real outbursts", loc="left", fontsize=15, pad=12)
    save(fig, "chart-real-outbursts")


if __name__ == "__main__":
    s = read("sensor")
    warnings(s["alarms"]); calibration(s); real(read("susceptibility"), read("sar"), read("weather"))

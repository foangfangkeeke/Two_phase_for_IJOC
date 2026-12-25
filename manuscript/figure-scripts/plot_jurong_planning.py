"""Redraw the two planning figures from the archived R28-S5-F50-C4 plans."""

import argparse
import csv
import json
from pathlib import Path
from subprocess import check_output

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
import numpy as np


MANUSCRIPT = Path(__file__).resolve().parents[1]
OUTPUT = MANUSCRIPT / "figures/ch05"
INPUTS = "235ca54:manuscript/data/figure_inputs/"
AUDIT = "cd6bcbd:experiments/section53_2026-11-09/exports/"
ROUTES = ("41", "49", "66", "98", "98M", "183", "333", "334", "335")
PLANS = ("C4_noDWC_EF", "C4_DWC")
INK, BLUE, RUST = "#243549", "#264e76", "#9b4729"
GREEN, GRAY, LIGHT = "#477967", "#c4cfd8", "#dce4e9"
PLAN_MARKS = (("No DWC installed", BLUE, "o", "white"), ("DWC installed", RUST, "s", RUST))


def archived(blob):
    return check_output(["git", "show", blob], cwd=MANUSCRIPT, encoding="utf-8-sig")


def clock(minute):
    return f"{int(minute) // 60 % 24:02d}:{int(minute) % 60:02d}"


def route_means():
    records = csv.DictReader(archived(AUDIT + "baseline_routes.csv").splitlines())
    rows = {(r["route"], r["scenario"], r["run_id"]): r for r in records}
    config = archived("cd6bcbd:data/R28_N5_data/globalCfg.txt").splitlines()
    rates = config[config.index("# chargeRate") + 1].split(",")
    plug_rate, dwc_rate = float(rates[0]), float(rates[2])
    means = []
    for route in ROUTES:
        scenarios = []
        for case in map(str, range(5)):
            off, on = [rows[route, case, plan] for plan in PLANS]
            assert off["buses"] == on["buses"]
            assert off["plug_available_minutes"] == on["plug_available_minutes"]
            assert float(off["scenario_probability"]) == float(on["scenario_probability"]) == .2
            buses = int(on["buses"])
            scenarios.append((plug_rate * float(on["plug_available_minutes"]) / buses,
                              dwc_rate * float(on["dwc_available_minutes"]) / buses,
                              float(off["battery_kwh"]), float(on["battery_kwh"])))
        means.append(np.mean(scenarios, axis=0))
    return np.asarray(means).T


def panel_caption(axis, title, offset):
    axis.annotate(title, xy=(.5, 0), xycoords="axes fraction",
                  xytext=(0, -offset), textcoords="offset points",
                  ha="center", va="top", fontsize=9)


def station_and_routes():
    minutes = np.asarray(json.loads(archived(INPUTS + "jurong-occupancy-bins.json")))
    bins = np.arange(300, 1560, 30)
    mean_occupancy = minutes.reshape(5, 2, len(bins)).mean(axis=0) / 30
    plug, dwc, battery_off, battery_on = route_means()
    fig = plt.figure(figsize=(6.25, 3.70))
    occ = fig.add_axes([.105, .661, .86, .247])
    opp = fig.add_axes([.105, .106, .411, .366])
    bat = fig.add_axes([.606, .106, .359, .366], sharey=opp)
    panel_caption(occ, "(a) Plug occupancy at Jurong East", 27)
    for series, (label, color, marker, face) in zip(mean_occupancy, PLAN_MARKS):
        occ.plot(bins, series, color=color, marker=marker, markerfacecolor=face,
                 markersize=2.9, markeredgewidth=.65, linewidth=1.12,
                 label=f"{label} (mean {series.mean():.2f})")
    occ.set(ylim=(-.10, 4.18), xlim=(290, 1540), yticks=range(5), ylabel="Occupied plugs")
    ticks = np.arange(300, 1501, 120)
    occ.set_xticks(ticks, [clock(x) for x in ticks])
    occ.set_xlabel("Start of half-hour interval", labelpad=2)
    occ.grid(axis="y")
    occ.legend(loc="lower center", ncol=2, bbox_to_anchor=(.5, .11), borderaxespad=0)

    # Align both captions below the left panel's legend.
    panel_caption(opp, "(b) Potential charging energy", 42)
    panel_caption(bat, "(c) Battery capacity", 42)
    rows = np.arange(len(ROUTES))
    for axis in (opp, bat):
        for i in (ROUTES.index("49"), ROUTES.index("333")):
            axis.axhspan(i - .48, i + .48, color="#eef2f5", linewidth=0, zorder=0)
        axis.grid(axis="x")
        axis.set_ylim(len(rows) - .48, -.52)
    opp.set_yticks(rows, ROUTES)
    for label in opp.get_yticklabels():
        if label.get_text() in ("49", "333"):
            label.set_fontweight("bold")
    bat.tick_params(labelleft=False)
    opp.set_ylabel("Bus route")
    opp.barh(rows, plug, height=.52, color="#aec3d2", label="Plug-in")
    positive_dwc = dwc > 0
    opp.barh(rows[positive_dwc], dwc[positive_dwc], left=plug[positive_dwc],
             height=.52, facecolor="#ac7452", edgecolor="white",
             hatch="////", linewidth=0, label="DWC")
    opp.set(xlim=(0, 465), xticks=range(0, 401, 100), xlabel="Potential grid-side kWh per bus-day")
    opp.legend(loc="upper center", ncol=2, bbox_to_anchor=(.5, -.26), borderaxespad=0)
    bat.hlines(rows, battery_on, battery_off, color="#8c9ba6", linewidth=1.1)
    for values, (_, color, marker, face), size in zip((battery_off, battery_on), PLAN_MARKS, (28, 10)):
        bat.scatter(values, rows, marker=marker, s=size, facecolor=face, edgecolor=color,
                    linewidth=.85, zorder=3)
    bat.set(xlim=(0, 407), xticks=range(0, 401, 100), xlabel="kWh per bus")
    for route in ("49", "333"):
        i = ROUTES.index(route)
        bat.annotate(f"{battery_off[i]:.0f}", (battery_off[i], i), xytext=(5, 0),
                     textcoords="offset points", va="center", color=INK, fontsize=7.5)
        if battery_off[i] != battery_on[i]:
            bat.annotate(f"{battery_on[i]:.0f}", (battery_on[i], i), xytext=(-5, 0),
                         textcoords="offset points", ha="right", va="center", color=RUST, fontsize=7.5)
    fig.savefig(OUTPUT / "jurong-station-and-routes.pdf", bbox_inches="tight", pad_inches=.035)
    plt.close(fig)


def plug_timeline():
    example = json.loads(archived(INPUTS + "jurong-reallocation.json"))["example"]
    first, last = example["timeline"]
    start, end = example["swap"]
    edges = np.arange(first, last + 1)
    fig = plt.figure(figsize=(6.25, 3.02))
    # Leave more space between the two schedules than below the layover bars.
    grid = fig.add_gridspec(5, 1, height_ratios=(.34, .15, 1, .42, 1), left=.17, right=.98,
                            bottom=.12, top=.86, hspace=0)
    dwell = fig.add_subplot(grid[0])
    no = fig.add_subplot(grid[2], sharex=dwell)
    yes = fig.add_subplot(grid[4], sharex=dwell, sharey=no)
    for row, (a, b), route, color in zip((1, 0), example["dwell"], ("333", "49"), (GREEN, BLUE)):
        dwell.broken_barh([(a, b-a)], (row-.20, .4), facecolor=color)
        dwell.text(-.055, row, f"{route} layover", transform=dwell.get_yaxis_transform(),
                   ha="right", va="center", fontsize=8.2)
    dwell.set(xlim=(first, last), ylim=(-.4, 1.4))
    dwell.set_axis_off()
    for axis, uses, plan, route in zip((no, yes), example["stacks"],
                                       ("No DWC installed", "DWC installed"), ("333", "49")):
        base = np.zeros(len(edges))
        for counts, color in ((uses[0], BLUE), (uses[1], GREEN), (uses[2], GRAY)):
            top = base + np.r_[counts, counts[-1]]
            axis.fill_between(edges, base, top, step="post", facecolor=color, linewidth=0)
            base = top
        axis.set(xlim=(first, last), ylim=(0, 4.15), yticks=range(5))
        axis.tick_params(axis="y", labelsize=8.5)
        for level in (1, 2, 3):
            axis.axhline(level, color="white", linewidth=.45)
        axis.add_patch(Rectangle((start, 0), end-start, 1, fill=False,
                                 edgecolor="#b32136", linewidth=1.55, zorder=5, clip_on=False))
        axis.text((start+end)/2, .5, route, ha="center", va="center", color="white",
                  fontsize=8.7, fontweight="bold")
        axis.text(-.060, .52, plan, ha="right", va="center", fontsize=8.6,
                  transform=axis.transAxes)
    ticks = edges[::3]
    yes.set_xticks(ticks, [clock(t) for t in ticks])
    yes.set_xticks(edges, minor=True)
    for tick, minute in zip(yes.get_xticklabels(), ticks):
        if minute in (start, end):
            tick.set_color("#b32136")
            tick.set_fontweight("bold")
    yes.tick_params(axis="x", which="minor", length=2)
    no.tick_params(axis="x", bottom=False, labelbottom=False)
    handles = [Patch(facecolor=c, label=s) for c, s in
               ((BLUE, "Route 49"), (GREEN, "Route 333"), (GRAY, "Other buses"))]
    fig.legend(handles=handles, loc="upper right", bbox_to_anchor=(.986, .99), ncol=3)
    fig.text(.17, .937, "Occupied plugs", fontsize=8.6, fontweight="semibold")
    fig.savefig(OUTPUT / "jurong-plug-timeline.pdf", bbox_inches="tight", pad_inches=.035)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    OUTPUT = parser.parse_args().output_dir.resolve()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 8, "text.color": INK,
                         "axes.labelcolor": INK, "axes.edgecolor": "#9daab4", "axes.linewidth": .6,
                         "axes.spines.left": False, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.axisbelow": True, "grid.color": LIGHT, "grid.linewidth": .5,
                         "xtick.major.size": 0, "ytick.major.size": 0, "xtick.color": INK, "ytick.color": INK,
                         "legend.fontsize": 7.5, "legend.frameon": False, "legend.handlelength": 1.4,
                         "legend.columnspacing": 1.1, "pdf.fonttype": 42, "hatch.linewidth": .45}):
        station_and_routes()
        plug_timeline()

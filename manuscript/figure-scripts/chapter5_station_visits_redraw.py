"""Plot the 40 R28 service plans as observed station-by-scenario counts.

Input is charger_visits_by_station_r28_n40.csv from
plot_charger_visits_r28_n40.py and data/R28_N40_data in commit
cd6bcbdddc35f7947f7d375d8bada697a2d28af5. The original visit-counting method,
including zero-dwell arrivals, is retained.
"""

import argparse
import csv
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
WIDTH, HEIGHT = 280.8, 180  # PostScript points at 0.6 of the manuscript text width
INK = "#202528"
STATIONS = (
    ("Bt Batok Int", "Bukit Batok", "#294f7a", "o", -.17),
    ("Jurong East Int", "Jurong East", "#a94a23", "^", .17),
    ("Clementi Int", "Clementi", "#426e47", "s", -.13),
    ("Jurong Town Hall Int", "Jurong Town Hall", "#435057", "D", 0),
    ("Tengah Int", "Tengah", "#79518b", "v", .13),
)
SCENARIOS = tuple(range(1, 41))


def read_visits(path):
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    counts = {(int(row["scenario_number"]), row["station"]): int(row["visits"]) for row in rows}
    expected = {(scenario, station) for scenario in SCENARIOS for station, *_ in STATIONS}
    if len(rows) != len(expected) or counts.keys() != expected or min(counts.values()) < 0:
        raise ValueError("Expected one nonnegative visit count per scenario and station.")
    if {row["scenario"] for row in rows if int(row["scenario_number"]) == 1} != {"base"}:
        raise ValueError("Expected scenario 1 to be the base service plan.")
    return np.array([[counts[scenario, station] for scenario in SCENARIOS]
                     for station, *_ in STATIONS])


def draw_figure(counts):
    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72))
    ax = fig.add_axes((42 / WIDTH, 35 / HEIGHT, (WIDTH - 50) / WIDTH, 114 / HEIGHT))
    ax.set_axisbelow(True)
    ax.axvspan(.52, 1.48, facecolor="#ebeff3", zorder=0)
    ax.grid(axis="y", color="#dadde0", linewidth=.52)

    handles = []
    for observations, (_, name, color, marker, offset) in zip(counts, STATIONS, strict=True):
        # A slight horizontal dodge keeps nearby station observations distinguishable.
        (handle,) = ax.plot(np.asarray(SCENARIOS) + offset, observations, linestyle="none",
                            marker=marker, markersize=2.45, markerfacecolor=color,
                            markeredgecolor="white", markeredgewidth=.22,
                            label=name, zorder=3)
        handles.append(handle)

    upper = int(np.ceil(counts.max() / 200) * 200)
    ax.set(xlim=(.4, 40.6), ylim=(0, upper), xlabel="Scenario number", ylabel="Scheduled visits")
    ax.set_xticks((1, 5, 10, 15, 20, 25, 30, 35, 40),
                  ("1\n(base)", "5", "10", "15", "20", "25", "30", "35", "40"))
    ax.set_yticks(range(0, upper + 1, 200))
    for edge in ("top", "right"):
        ax.spines[edge].set_visible(False)
    for edge in ("left", "bottom"):
        ax.spines[edge].set(color=INK, linewidth=.66)
    ax.tick_params(axis="both", width=.55, length=2.1, pad=2.8, colors=INK, labelsize=8.1)
    ax.xaxis.label.set(size=9.1, color=INK)
    ax.yaxis.label.set(size=9.1, color=INK)
    ax.xaxis.labelpad = 2
    ax.yaxis.labelpad = 4

    legend_style = dict(loc="center", frameon=False, fontsize=8.6, markerscale=1.42,
                        handlelength=.75, handletextpad=.42, columnspacing=1.3, labelcolor=INK)
    fig.legend(handles=handles[:2], bbox_to_anchor=(.55, 171 / HEIGHT), ncol=2, **legend_style)
    fig.legend(handles=handles[2:], bbox_to_anchor=(.55, 159 / HEIGHT), ncol=3, **legend_style)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "manuscript/data/figure_inputs/charger_visits_by_station_r28_n40.csv")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_suffix(".pdf"))
    args = parser.parse_args()

    with mpl.rc_context({"font.family": "Times New Roman", "pdf.fonttype": 42,
                         "figure.facecolor": "white"}):
        fig = draw_figure(read_visits(args.input))
        fig.savefig(args.output, metadata={
            "Title": "Scheduled visits to the five existing plug-in stations across the R28-S40 service plans",
            "Subject": (
                "The 200 counts use the R28_N40_data inputs at commit cd6bcbdd, counting "
                "scheduled trip starts at plug-in stations, including zero-dwell visits. "
                "Scenario 1 is the base plan."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()

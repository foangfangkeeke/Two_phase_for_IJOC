"""Show changes in scheduled station visits relative to the R28 base plan.

The input is the station-visit export used by chapter5_station_visits_redraw.py.
The columns follow the original input order, starting with the base plan.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Rectangle
import numpy as np

from chapter5_station_visits_redraw import ROOT, SCENARIOS, STATIONS, read_visits


WIDTH, HEIGHT = 280.8, 149  # PostScript points
INK = "#202528"
RULE = "#a5aaaf"
GRID = "#e5e7e9"
TICK_INDICES = (1, 5, 10, 15, 20, 25, 30, 35, 40)
COLORS = (
    "#184469", "#437aa3", "#83aec9", "#cbddea", "#ffffff",
    "#f2d1be", "#e4a17d", "#c96e4f", "#953d2d",
)
BOUNDARIES = (-150.5, -75.5, -30.5, -15.5, -.5, .5, 15.5, 30.5, 75.5, 150.5)


def draw_figure(counts):
    differences = counts - counts[:, [0]]
    if np.max(np.abs(differences)) > 150:
        raise ValueError("Visit changes exceed the shared color scale.")

    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(HEIGHT, 0))
    ax.axis("off")
    cmap = ListedColormap(COLORS)
    norm = BoundaryNorm(BOUNDARIES, cmap.N)
    row_edges = 23 + 13.3 * np.arange(len(STATIONS) + 1)
    row_centers = (row_edges[:-1] + row_edges[1:]) / 2

    def text(x, y, value, *, size=8.2, align="center", bold=False):
        ax.text(x, y, value, color=INK, fontsize=size, ha=align, va="center",
                fontweight="bold" if bold else "normal", zorder=3)

    matrix_left = 71
    cell_width = 4.29
    x_edges = matrix_left + cell_width * np.arange(len(SCENARIOS) + 1)
    centers = (x_edges[:-1] + x_edges[1:]) / 2
    ax.pcolormesh(x_edges, row_edges, differences, cmap=cmap, norm=norm,
                  shading="flat", edgecolors=GRID, linewidth=.20, antialiased=False)
    ax.add_patch(Rectangle((x_edges[0], row_edges[0]), cell_width, row_edges[-1] - row_edges[0],
                           fill=False, edgecolor="#768995", linewidth=.74, zorder=2))
    text(centers[0], 10.3, "Base plan", size=8.1, bold=True)
    ax.plot((centers[0], centers[0]), (15.5, row_edges[0]), color="#768995", lw=.55)

    for scenario in TICK_INDICES:
        x = centers[scenario - 1]
        ax.plot((x, x), (row_edges[-1], row_edges[-1] + 2.5), color=RULE, lw=.47)
        text(x, row_edges[-1] + 7.4, str(scenario), size=7.7, bold=scenario == 1)

    text(265, 12.6, "Base\nvisits", size=8.1, bold=True)
    for y, (_, name, *_), base in zip(row_centers, STATIONS, counts[:, 0], strict=True):
        text(matrix_left - 4.2, y, name, size=8.4, align="right")
        text(265, y, f"{int(base):,}", size=8.6)
    ax.plot((252, 252), (row_edges[0], row_edges[-1]), color=GRID, lw=.55)
    text((x_edges[0] + x_edges[-1]) / 2, 107.5, "Scenario index", size=8.6)

    legend_left, legend_width = 44, 192.8
    step = legend_width / len(COLORS)
    for i, color in enumerate(COLORS):
        ax.add_patch(Rectangle((legend_left + i * step, 117), step, 6.5,
                               facecolor=color, edgecolor=GRID, linewidth=.32))
    for position, value in ((0, "−150"), (1, "−75"), (2, "−30"), (3, "−15"), (4.5, "0"),
                            (6, "+15"), (7, "+30"), (8, "+75"), (9, "+150")):
        text(legend_left + position * step, 129.5, value, size=7.2)
    text(WIDTH / 2, 140.7, "Change from base visits (binned)", size=8.5)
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
            "Title": "Changes in scheduled station visits relative to the R28-S40 base plan",
            "Subject": (
                "Each cell shows the signed change in scheduled visits for one station and one "
                "service plan. All 40 scenarios follow the original index, including the zero "
                "base-plan column. The common color scale uses symmetric bins."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()

"""Redraw the original vehicle-duty diagram at the manuscript's text width.

The station order, DWC link 2–3, and shared station 4 come from
manuscript/figures/duty_chain.py in commit 61a9ff4.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle
from matplotlib.textpath import TextPath


WIDTH = 468  # PostScript points
TOP, BOTTOM = 26, 166
UPPER, LOWER = 69, 148
STATIONS = {1: 88, 2: 120, 3: 155, 4: 221, 5: 254, 6: 287, 7: 355}
TEXT = "#161616"
INK = "#202a35"
RULE = "#475463"
DWC = "#235e83"
SHARED = "#934926"
SHARED_FILL = "#fbf0e9"


def draw_figure():
    fig = plt.figure(figsize=(WIDTH / 72, (BOTTOM - TOP) / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(BOTTOM, TOP))
    ax.axis("off")

    def label(x, y, value, *, size=8.7, color=TEXT, align="center", bold=False):
        return ax.text(x, y, value, color=color, fontsize=size, ha=align, va="center",
                       fontweight="bold" if bold else "normal", zorder=6)

    def arrow(start, end, y, *, color=INK, line=.82, head=6.8):
        ax.add_patch(FancyArrowPatch((start, y), (end, y), arrowstyle="-|>",
                                    mutation_scale=head, linewidth=line, color=color,
                                    shrinkA=0, shrinkB=0, zorder=3))

    def station(number, x, y):
        if number == 4:
            marker = Rectangle((x - 6.4, y - 6.4), 12.8, 12.8, facecolor=SHARED_FILL,
                               edgecolor=SHARED, linewidth=1.06, zorder=5)
        else:
            marker = Circle((x, y), 6.15, facecolor="white", edgecolor=INK,
                            linewidth=.86, zorder=5)
        ax.add_patch(marker)
        label(x, y + .2, str(number), size=8.5)

    def trip_span(first, last, name):
        left, right = STATIONS[first], STATIONS[last]
        center = (left + right) / 2
        rail = 46
        title = label(center, rail, name, size=9.3)
        title_width = TextPath((0, 0), name, prop=title.get_fontproperties()).get_extents().width
        gap = title_width / 2 + 4
        end = UPPER - 7.2
        ax.plot([left, left, center - gap], [end, rail, rail], color=RULE, linewidth=.76)
        ax.plot([center + gap, right, right], [rail, rail, end], color=RULE, linewidth=.76)

    trip_span(1, 3, "Trip 1")
    trip_span(4, 6, "Trip 2")
    label(322, 46, "Further trips")
    ax.plot((322, 322), (52.7, 62), color=RULE, linewidth=.65)
    label(12, 46, "Bus 1 duty", size=9.5, align="left", bold=True)
    label(188, 52, "Transfer link", size=8.5)

    for x in (35, 423):
        ax.add_patch(Rectangle((x - 23, UPPER - 10.5), 46, 21, facecolor="white",
                               edgecolor=INK, linewidth=.82, zorder=4))
        label(x, UPPER, "Depot", size=9)
    for start, end in ((59, 80), (96, 112), (163, 213), (229, 246),
                       (262, 279), (295, 310), (335, 347), (363, 399)):
        arrow(start, end, UPPER)
    arrow(128, 147, UPPER, color=DWC, line=1.65, head=7.2)
    for x in (318.4, 322, 325.6):
        ax.add_patch(Circle((x, UPPER), .72, facecolor=INK, edgecolor="none", zorder=4))
    for number, x in STATIONS.items():
        station(number, x, UPPER)
    label(137.5, 92, "Selected DWC link", color=DWC)
    label(423, 92, "Overnight charging", size=8.5)

    shared_x = STATIONS[4]
    for start, end in ((UPPER + 7.5, 105.5), (125.5, LOWER - 7.8)):
        ax.plot((shared_x, shared_x), (start, end), linewidth=.92,
                linestyle=(0, (2.2, 2.1)), color=SHARED, zorder=2)
    ax.add_patch(Rectangle((166, 105.5), 110, 20, facecolor=SHARED_FILL,
                           edgecolor=SHARED, linewidth=.85, zorder=4))
    label(shared_x, 115.5, "Shared plug-in chargers", size=8.8)

    label(125, LOWER, "Bus 2 duty", size=9.5, align="right", bold=True)
    arrow(135, 213, LOWER)
    arrow(229, 292, LOWER)
    station(4, shared_x, LOWER)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for artist in ax.texts:
        bounds = artist.get_window_extent(renderer)
        assert fig.bbox.contains(bounds.x0, bounds.y0), artist.get_text()
        assert fig.bbox.contains(bounds.x1, bounds.y1), artist.get_text()
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).with_suffix('.pdf'))
    args = parser.parse_args()
    settings = {"font.family": "Times New Roman", "pdf.fonttype": 42, "figure.dpi": 144,
                "figure.facecolor": "white"}
    with mpl.rc_context(settings):
        fig = draw_figure()
        fig.savefig(args.output, facecolor="white", metadata={
            "Title": "A vehicle duty with in-motion and plug-in charging opportunities",
            "Subject": (
                "Bus 1 departs the depot, receives dynamic wireless charging on the selected "
                "link from station 2 to station 3, shares station 4 plug-in chargers with "
                "Bus 2, and returns to the depot for overnight charging. "
                "The schematic uses illustrative spacing."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()

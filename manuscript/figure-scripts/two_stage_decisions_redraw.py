"""Draw the timing of decisions across service-plan scenarios.

The shared layout and scenario-dependent decisions come from
two_stage_decisions.py in commit 61a9ff4 and Section 3 of the manuscript.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle


WIDTH, HEIGHT = 468, 176  # PostScript points
TEXT = "#161616"
RULE = "#475463"
DWC = "#235e83"
DWC_FILL = "#eef4f8"
REALIZED = "#614b7c"
REALIZED_FILL = "#f2edf7"


def draw_figure():
    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(HEIGHT, 0))
    ax.axis("off")

    def label(x, y, value, *, size=8.5, color=TEXT, bold=False, align="center"):
        ax.text(x, y, value, fontsize=size, color=color, ha=align, va="center",
                fontweight="bold" if bold else "normal", linespacing=1.1, zorder=5)

    def box(x, y, w, h, fill, edge, line):
        ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=edge,
                               linewidth=line, zorder=1))

    label(14, 17, "Stage 1", size=9.55, bold=True, align="left")
    label(14, 31, "Before the service plan is known", size=8.45, align="left")
    label(172, 17, "Stage 2", size=9.55, bold=True, align="left")
    label(172, 31, "Implement the realized plan", size=8.45, align="left")

    box(14, 85, 113, 40, DWC_FILL, DWC, .95)
    label(70.5, 99, "Common DWC layout", size=9.05, color=DWC)
    label(70.5, 112, "Evaluate all service plans", size=8.4)
    ax.plot((127, 151), (105, 105), color=DWC, linewidth=.95, zorder=2)
    ax.plot((151, 151), (62, 146), color=RULE, linewidth=.75, zorder=2)

    for y, plan in ((62, "Service plan 1"), (94, "Service plan 2")):
        box(172, y - 9, 94, 18, "white", RULE, .65)
        ax.plot((151, 172), (y, y), color=RULE, linewidth=.84,
                linestyle=(0, (2.6, 2.3)), zorder=3)
        label(219, y, plan)
    for y in (111, 115, 119):
        ax.add_patch(Circle((219, y), .68, facecolor=TEXT, edgecolor="none", zorder=3))

    selected = 146
    box(172, selected - 16, 282, 32, REALIZED_FILL, REALIZED, .98)
    ax.plot((151, 172), (selected, selected), color=REALIZED, linewidth=.84, zorder=3)
    label(219, selected - 5.5, r"Service plan $n$", size=9, color=REALIZED, bold=True)
    label(219, selected + 6, "(Realized)", size=8.05)
    ax.add_patch(FancyArrowPatch((257, selected), (291, selected), arrowstyle="-|>",
                                mutation_scale=6.5, linewidth=.81, color=REALIZED,
                                shrinkA=0, shrinkB=0, zorder=3))
    label(370, selected - 5.7, "Route-level battery sizes", size=8.45)
    label(370, selected + 5.7, "Representative-day charging schedule", size=8.45)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for label_artist in ax.texts:
        bounds = label_artist.get_window_extent(renderer)
        assert fig.bbox.contains(bounds.x0, bounds.y0), label_artist.get_text()
        assert fig.bbox.contains(bounds.x1, bounds.y1), label_artist.get_text()
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).with_suffix('.pdf'))
    args = parser.parse_args()
    settings = {"font.family": "Times New Roman", "mathtext.fontset": "stix", "pdf.fonttype": 42,
                "figure.dpi": 144, "figure.facecolor": "white"}
    with mpl.rc_context(settings):
        fig = draw_figure()
        fig.savefig(args.output, facecolor="white", metadata={
            "Title": "Timing of decisions under alternative service plans",
            "Subject": (
                "All candidate service plans inform a common DWC layout before "
                "the service plan is known. Service plan n illustrates one realization. "
                "The installed layout and realized plan guide route-level battery sizes "
                "and a representative-day charging schedule."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()

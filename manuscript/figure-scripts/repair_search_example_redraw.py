"""Draw the repair-search example for Appendix B.

The trial order, feasibility, and nested excluded regions follow
repair_search_example.png and the text accompanying the figure.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle


WIDTH, HEIGHT = 374.4, 221  # PostScript points at 0.8 of the manuscript text width
TEXT = "#161616"
INK = "#202a35"
GUIDE = "#707d87"
DWC = "#235e83"
BATTERY = "#934926"
ORIGINAL_REGION = "#b6c7cf"
ADDED_REGION = "#e4edf1"


def draw_figure():
    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(HEIGHT, 0))
    ax.axis("off")

    left, right, top, bottom = 44, 352, 18, 171
    start_x, first_x, battery_y = 107, 330, 136
    link_trial_x = (start_x + first_x) / 2
    third_y = 35
    fourth_y = (battery_y + third_y) / 2

    def label(x, y, value, *, size=9.5, color=TEXT, align="center", rotation=0):
        ax.text(x, y, value, fontsize=size, color=color, ha=align, va="center",
                rotation=rotation, zorder=6)

    def arrow(start, end, *, color=INK, weight=.85, head=7.2):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=head,
                                    color=color, linewidth=weight, shrinkA=0, shrinkB=0,
                                    zorder=4))

    def marker(x, y, *, feasible=False, trial=None, radius=5.3):
        ax.add_patch(Circle((x, y), radius, facecolor="white" if feasible else INK,
                            edgecolor=INK, linewidth=1.05, zorder=5))
        if trial is not None:
            label(x, y, str(trial), size=8.2, color=INK if feasible else "white")

    # The original rectangle is a subset of the rectangle excluded by trial 4.
    for anchor_x, anchor_y, fill in ((link_trial_x, fourth_y, ADDED_REGION),
                                     (start_x, battery_y, ORIGINAL_REGION)):
        ax.add_patch(Rectangle((left, anchor_y), anchor_x - left, bottom - anchor_y,
                               facecolor=fill, edgecolor=GUIDE, linewidth=.72, zorder=1))

    arrow((left, bottom), (right, bottom))
    arrow((left, bottom), (left, top))
    ax.plot((start_x, first_x), (battery_y, battery_y), color=GUIDE, linewidth=.58, zorder=2)
    ax.plot((link_trial_x, link_trial_x), (third_y, battery_y), color=GUIDE, linewidth=.58, zorder=2)

    # Offset opposite trial arrows from each other along the same guide.
    arrow((start_x + 4, battery_y + 8), (first_x - 3, battery_y + 8),
          color=BATTERY, weight=1.2)
    arrow((first_x - 4, battery_y - 8), (link_trial_x + 4, battery_y - 8),
          color=BATTERY, weight=1.2)
    arrow((link_trial_x - 8, battery_y - 4), (link_trial_x - 8, third_y + 4),
          color=DWC, weight=1.2)
    arrow((link_trial_x + 8, third_y + 4), (link_trial_x + 8, fourth_y - 4),
          color=DWC, weight=1.2)

    marker(start_x, battery_y)
    marker(first_x, battery_y, feasible=True, trial=1)
    marker(link_trial_x, battery_y, trial=2)
    marker(link_trial_x, third_y, feasible=True, trial=3)
    marker(link_trial_x, fourth_y, trial=4)

    label(277, 154, "Battery trials", color=BATTERY)
    label(277, 164, "One level per selected route", size=8.7)
    label(link_trial_x + 16, 52, "DWC link trials", color=DWC, align="left")

    label(start_x, 109, "Original cut anchor")
    label(start_x, 123, r"$(w^*, z_\omega^*)$", size=10)
    label(link_trial_x + 16, fourth_y, "Strengthened cut anchor", align="left")
    label(link_trial_x + 16, fourth_y + 14, r"$(w^+, z_\omega^+)$", size=10, align="left")

    label((left + right) / 2, 183, r"Battery configuration $z_\omega$", size=10)
    label(23, (top + bottom) / 2, r"DWC layout $w$", size=10, rotation=90)

    legend_y = 210
    for x, fill, name in ((13, ORIGINAL_REGION, "Original excluded region"),
                          (127, ADDED_REGION, "Additional excluded region")):
        ax.add_patch(Rectangle((x, legend_y - 3.5), 7, 7, facecolor=fill,
                               edgecolor=GUIDE, linewidth=.65))
        label(x + 11, legend_y, name, size=8.7, align="left")
    marker(257, legend_y, radius=3.6)
    label(265, legend_y, "Infeasible", size=8.7, align="left")
    marker(323, legend_y, feasible=True, radius=3.6)
    label(331, legend_y, "Feasible", size=8.7, align="left")
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).with_suffix('.pdf'))
    args = parser.parse_args()
    settings = {
        "font.family": "Times New Roman",
        "mathtext.fontset": "custom",
        "mathtext.rm": "Times New Roman",
        "mathtext.it": "Times New Roman:italic",
        "mathtext.fallback": "stix",
        "pdf.fonttype": 42,
        "figure.facecolor": "white",
    }
    with mpl.rc_context(settings):
        fig = draw_figure()
        fig.savefig(args.output, metadata={
            "Title": "Repair search and excluded regions for one scenario",
            "Subject": (
                "Trials 1 and 2 select battery-upgrade prefixes. Trials 3 and 4 select DWC "
                "link prefixes. Trial 4 is the strengthened infeasible anchor, whose "
                "monotone cut includes the original excluded region and an additional region."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()
